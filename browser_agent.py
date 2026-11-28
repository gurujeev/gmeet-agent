import asyncio
import os
import tempfile

import edge_tts
import pygame
from playwright.async_api import async_playwright

from agent_core import shared_state
from config import CHROME_CDP_URL, TTS_OUTPUT_DEVICE
from telegram_agent import listen_for_telegram_replies, send_notification
from audio_and_caption_agent import monitor_meeting_content
from vision_agent import monitor_presentation_screenshots

AUDIO_READY = False
try:
    if TTS_OUTPUT_DEVICE:
        pygame.mixer.init(devicename=TTS_OUTPUT_DEVICE)
    else:
        pygame.mixer.init()
    AUDIO_READY = True
    print("🔊 Tamil TTS playback initialized.")
except Exception as exc:
    print("⚠️ Audio initialization warning:", repr(exc))

async def play_tamil_audio(text: str):
    if not AUDIO_READY:
        await send_notification("⚠️ TTS audio is unavailable on this PC.")
        return
    filepath = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp:
            filepath = tmp.name
        await edge_tts.Communicate(text, "ta-IN-ValluvarNeural").save(filepath)
        pygame.mixer.music.load(filepath)
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            await asyncio.sleep(0.2)
        pygame.mixer.music.unload()
    except Exception as exc:
        print("Tamil TTS error:", repr(exc))
        await send_notification(f"❌ Tamil TTS error: {exc}")
    finally:
        if filepath and os.path.exists(filepath):
            try:
                os.remove(filepath)
            except OSError:
                pass

async def _send_meet_chat(page, message: str):
    # The selectors are best-effort and may need adjustment if Meet changes.
    chat_button = page.locator("[aria-label*='Chat with everyone']").first
    try:
        if await chat_button.count() and await chat_button.is_visible():
            await chat_button.click()
            await asyncio.sleep(0.5)
    except Exception:
        pass

    selectors = [
        "textarea[aria-label*='Send a message']",
        "[contenteditable='true'][role='textbox']",
        "textarea[placeholder*='Send a message']",
    ]
    for selector in selectors:
        field = page.locator(selector).last
        try:
            if await field.count() and await field.is_visible():
                await field.fill(message)
                await field.press("Enter")
                return True
        except Exception:
            continue
    return False

async def outbound_chat_loop(page):
    print("📨 Meet chat sender ready.")
    while shared_state.meeting_active:
        try:
            message = await asyncio.wait_for(shared_state.outbound_chat_queue.get(), timeout=1)
        except asyncio.TimeoutError:
            continue
        try:
            sent = await _send_meet_chat(page, message)
            if sent:
                print("✅ Message sent to Meet chat.")
                await send_notification("✅ Message sent to Meet chat.")
            else:
                await send_notification("⚠️ Could not find the Meet chat input. Open the in-call chat panel and try again.")
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            print("Meet chat error:", repr(exc))
            await send_notification(f"❌ Meet chat error: {exc}")

async def speak_queue_loop():
    print("🔊 Tamil speak queue ready.")
    while shared_state.meeting_active:
        try:
            text = await asyncio.wait_for(shared_state.speak_queue.get(), timeout=1)
        except asyncio.TimeoutError:
            continue
        await play_tamil_audio(text)

async def run_browser_agent(meeting_url: str = ""):
    print("\\n🌐 Starting Pameet using your normal Chrome (CDP)...")
    if not meeting_url:
        meeting_url = input("Paste your Google Meet URL: ").strip()
    if not meeting_url:
        raise ValueError("A Google Meet URL is required.")

    tasks = []
    browser = None
    context = None
    page = None
    shared_state.meeting_active = False

    async with async_playwright() as p:
        try:
            browser = await p.chromium.connect_over_cdp(CHROME_CDP_URL)
            print("✅ Connected to normal Chrome:", CHROME_CDP_URL)
            contexts = browser.contexts
            if not contexts:
                raise RuntimeError("No Chrome browser context found. Start Chrome with remote debugging first.")
            context = contexts[0]

            # Prefer an already-open Meet tab; otherwise open the provided URL.
            meet_pages = [pg for pg in context.pages if "meet.google.com" in pg.url]
            if meet_pages:
                page = meet_pages[0]
                print("Found an existing Google Meet tab:", page.url)
            else:
                page = await context.new_page()
                await page.goto(meeting_url, wait_until="domcontentloaded", timeout=60000)

            print("\\n" + "=" * 54)
            print("PAMEET — MANUAL MEET SETUP")
            print("=" * 54)
            print("1. Sign in to Google if needed.")
            print("2. Join the meeting manually.")
            print("3. Turn ON Google Meet captions (CC).")
            print("4. Tell participants that meeting content may be transcribed and sent to your Telegram.")
            print("5. Return here and press ENTER.")
            print("=" * 54)
            await asyncio.to_thread(input, "Press ENTER after joining the meeting... ")

            shared_state.meeting_active = True
            await send_notification("🚀 Pameet monitoring started. Use /help for commands.")
            tasks = [
                asyncio.create_task(listen_for_telegram_replies(), name="telegram"),
                asyncio.create_task(monitor_meeting_content(page), name="captions"),
                asyncio.create_task(monitor_presentation_screenshots(page), name="screenshots"),
                asyncio.create_task(outbound_chat_loop(page), name="meet-chat"),
                asyncio.create_task(speak_queue_loop(), name="tamil-tts"),
            ]
            print("🚀 Agents running. Press CTRL+C in this terminal to stop.")
            await asyncio.gather(*tasks)

        except asyncio.CancelledError:
            raise
        except KeyboardInterrupt:
            print("\\nStopping Pameet...")
        except Exception as exc:
            print("❌ Pameet startup/runtime error:", repr(exc))
        finally:
            shared_state.meeting_active = False
            for task in tasks:
                if not task.done():
                    task.cancel()
            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)
            # Do NOT close the CDP browser/context: it is the user's normal Chrome.
            try:
                if browser:
                    await browser.close()  # Disconnect Playwright; Chrome remains open.
            except Exception as exc:
                print("Chrome disconnect warning:", repr(exc))
            if AUDIO_READY:
                try:
                    pygame.mixer.quit()
                except Exception:
                    pass
            print("🏁 Pameet stopped. Your normal Chrome window remains open.")
