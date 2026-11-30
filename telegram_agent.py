import asyncio
import json
import os
import httpx

from agent_core import shared_state
from config import TELEGRAM_TOKEN, TELEGRAM_CHAT_ID
from llm_processor import summarize_meeting
from user_profile import (
    get_config,
    get_identity_words,
    update_keywords,
    lock_config,
    unlock_config,
)

API_ROOT = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}" if TELEGRAM_TOKEN else ""
_pending_action = None


def main_keyboard():
    return {"inline_keyboard": [
        [{"text": "📝 Summary", "callback_data": "meeting:summary"},
         {"text": "📄 Transcript", "callback_data": "meeting:transcript"}],
        [{"text": "👥 Speakers", "callback_data": "meeting:speakers"},
         {"text": "📸 Screenshot", "callback_data": "meeting:screenshot"}],
        [{"text": "🔔 Alert settings", "callback_data": "menu:alerts"},
         {"text": "👤 Profile", "callback_data": "menu:profile"}],
        [{"text": "💬 Send to Meet", "callback_data": "input:chat"},
         {"text": "🔊 Tamil voice", "callback_data": "input:speak"}],
    ]}


def alerts_keyboard():
    locked = get_config().get("locked", False)
    return {"inline_keyboard": [
        [{"text": "➕ Add keyword", "callback_data": "alerts:add"},
         {"text": "➖ Remove keyword", "callback_data": "alerts:remove"}],
        [{"text": "📋 View watch list", "callback_data": "alerts:list"}],
        [{"text": "🔒 Unlock settings" if locked else "🔐 Lock settings",
          "callback_data": "alerts:unlock" if locked else "alerts:lock"}],
        [{"text": "⬅️ Main menu", "callback_data": "menu:home"}],
    ]}


async def _telegram_request(method, data=None, files=None):
    if not API_ROOT:
        print("Telegram is not configured.")
        return {}

    async with httpx.AsyncClient(timeout=35.0) as client:
        if files:
            response = await client.post(f"{API_ROOT}/{method}", data=data, files=files)
        else:
            response = await client.post(f"{API_ROOT}/{method}", json=data or {})

        if response.is_error:
            print(f"❌ Telegram API error in {method}: {response.status_code} | {response.text}")
        response.raise_for_status()
        payload = response.json()
        if not payload.get("ok"):
            print(f"Telegram {method} returned:", payload)
        return payload


async def send_notification(message: str, reply_markup=None):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram not configured. Message:", message)
        return

    chunks = [message[i:i + 3900] for i in range(0, len(message), 3900)] or [""]
    for i, chunk in enumerate(chunks):
        data = {"chat_id": TELEGRAM_CHAT_ID, "text": chunk}
        # Telegram accepts reply_markup as an object in a JSON request.
        if reply_markup and i == len(chunks) - 1:
            data["reply_markup"] = reply_markup
        try:
            await _telegram_request("sendMessage", data=data)
        except Exception as exc:
            print("❌ send_notification failed:", repr(exc))


async def send_photo(photo_path: str, caption: str = "Pameet meeting screenshot"):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram not configured; screenshot saved:", photo_path)
        return
    try:
        with open(photo_path, "rb") as photo:
            await _telegram_request(
                "sendPhoto",
                data={"chat_id": TELEGRAM_CHAT_ID, "caption": caption[:900]},
                files={"photo": (os.path.basename(photo_path), photo, "image/png")},
            )
    except Exception as exc:
        print("Telegram photo upload error:", repr(exc))


async def answer_callback(callback_id, text=""):
    if not API_ROOT or not callback_id:
        return
    try:
        await _telegram_request("answerCallbackQuery",
                                data={"callback_query_id": callback_id, "text": text[:180]})
    except Exception as exc:
        print("Callback acknowledgement error:", repr(exc))


async def show_profile():
    config = get_config()
    profile = config.get("profile", {})
    alerts = config.get("alerts", {})
    message = (
        "👤 PAMEET • PROFILE\n\n"
        f"Name: {profile.get('name') or 'Not set'}\n"
        f"Nicknames: {', '.join(profile.get('nicknames', [])) or 'None'}\n"
        f"Positions: {', '.join(profile.get('positions', [])) or 'None'}\n\n"
        f"Personal mention words: {', '.join(get_identity_words()) or 'None'}\n"
        f"Watch keywords: {', '.join(alerts.get('custom_keywords', [])) or 'None'}\n"
        f"Settings: {'🔒 Locked' if config.get('locked') else '🔓 Unlocked'}"
    )
    await send_notification(message, main_keyboard())


async def show_watch_list():
    config = get_config()
    identity = get_identity_words()
    keywords = config.get("alerts", {}).get("custom_keywords", [])
    message = ("🔔 PAMEET • WATCH LIST\n\n👤 Personal mentions\n"
               + ("\n".join(f"• {x}" for x in identity) or "• None")
               + "\n\n🏷️ Custom keywords\n"
               + ("\n".join(f"• {x}" for x in keywords) or "• None"))
    await send_notification(message, alerts_keyboard())


async def handle_watch_add(keyword):
    config = get_config()
    if config.get("locked"):
        await send_notification("🔒 Settings are locked. Unlock them first.", alerts_keyboard())
        return
    keyword = (keyword or "").strip()
    if not keyword:
        await send_notification("Please send a non-empty keyword.", alerts_keyboard())
        return
    current = list(config.get("alerts", {}).get("custom_keywords", []))
    if any(x.casefold() == keyword.casefold() for x in current):
        await send_notification(f"⚠️ '{keyword}' is already on your watch list.", alerts_keyboard())
        return
    current.append(keyword)
    try:
        update_keywords(current)
        await send_notification(f"✅ Added '{keyword}' to your watch list.", alerts_keyboard())
    except Exception as exc:
        await send_notification(f"❌ Save failed: {exc}", alerts_keyboard())


async def handle_watch_remove(index):
    config = get_config()
    if config.get("locked"):
        await send_notification("🔒 Settings are locked. Unlock them first.", alerts_keyboard())
        return
    current = list(config.get("alerts", {}).get("custom_keywords", []))
    if not 0 <= index < len(current):
        await send_notification("That selection is no longer available.", alerts_keyboard())
        return
    removed = current.pop(index)
    try:
        update_keywords(current)
        await send_notification(f"🗑️ Removed '{removed}'.", alerts_keyboard())
    except Exception as exc:
        await send_notification(f"❌ Save failed: {exc}", alerts_keyboard())


async def show_remove_keyboard():
    keywords = get_config().get("alerts", {}).get("custom_keywords", [])
    if not keywords:
        await send_notification("Your custom keyword list is empty.", alerts_keyboard())
        return
    rows = [[{"text": f"❌ {word}"[:60], "callback_data": f"alerts:remove:{i}"}]
            for i, word in enumerate(keywords[:40])]
    rows.append([{"text": "⬅️ Back", "callback_data": "menu:alerts"}])
    await send_notification("Tap the keyword you want to remove:", {"inline_keyboard": rows})


async def run_meeting_action(action):
    if action == "summary":
        await send_notification("📝 Creating meeting summary…")
        try:
            summary = await asyncio.to_thread(summarize_meeting, list(shared_state.transcript_log))
            await send_notification("📝 MEETING SUMMARY\n\n" + str(summary), main_keyboard())
        except Exception as exc:
            await send_notification(f"❌ Summary failed: {exc}", main_keyboard())
    elif action == "transcript":
        lines = list(shared_state.transcript_log)
        await send_notification("📄 TRANSCRIPT\n\n" + ("\n".join(lines) or
                             "No transcript captured yet. Turn on Meet captions."), main_keyboard())
    elif action == "speakers":
        names = sorted(shared_state.speakers)
        await send_notification("👥 SPEAKERS\n\n" + ("\n".join(f"• {n}" for n in names)
                             or "No speakers captured yet."), main_keyboard())
    elif action == "screenshot":
        await shared_state.screenshot_queue.put(True)
        await send_notification("📸 Screenshot queued.", main_keyboard())
    else:
        await send_notification("Unknown meeting action.", main_keyboard())


async def _handle_command(message):
    global _pending_action
    parts = (message or "").strip().split(maxsplit=1)
    if not parts:
        return
    command = parts[0].lower().split("@")[0]
    argument = parts[1].strip() if len(parts) > 1 else ""
    print("⚙️ Handling command:", command)

    if command in ("/start", "/help", "/menu"):
        _pending_action = None
        await send_notification("👋 வணக்கம்! Welcome to Pameet.\n\nChoose an action:", main_keyboard())
    elif command in ("/profile", "/myprofile"):
        await show_profile()
    elif command == "/watch":
        if argument.lower() == "list":
            await show_watch_list()
        elif argument.lower().startswith("add "):
            await handle_watch_add(argument[4:])
        elif argument.lower().startswith("remove "):
            target = argument[7:].strip()
            items = get_config().get("alerts", {}).get("custom_keywords", [])
            idx = next((i for i, x in enumerate(items) if x.casefold() == target.casefold()), -1)
            await handle_watch_remove(idx)
        elif argument.lower() == "lock":
            lock_config()
            await send_notification("🔒 Configuration locked.", alerts_keyboard())
        elif argument.lower() == "unlock":
            unlock_config()
            await send_notification("🔓 Configuration unlocked.", alerts_keyboard())
        else:
            await send_notification("Alert settings:", alerts_keyboard())
    elif command in ("/summary", "/transcript", "/speakers", "/screenshot"):
        await run_meeting_action(command[1:])
    elif command == "/last":
        try:
            count = max(1, min(int(argument or "10"), 50))
        except ValueError:
            count = 10
        lines = list(shared_state.transcript_log[-count:])
        await send_notification("🕘 RECENT TRANSCRIPT\n\n" + ("\n".join(lines) or "No transcript yet."), main_keyboard())
    elif command == "/chat":
        if argument:
            await shared_state.outbound_chat_queue.put(argument)
            await send_notification("📨 Message queued for Meet chat.", main_keyboard())
        else:
            _pending_action = "chat"
            await send_notification("Type the message to send to Meet:")
    elif command == "/speak":
        if argument:
            await shared_state.speak_queue.put(argument)
            await send_notification("🔊 Voice message queued.", main_keyboard())
        else:
            _pending_action = "speak"
            await send_notification("Send the text Pameet should speak aloud:")
    else:
        await send_notification("Unknown command. Use /menu or /help.", main_keyboard())


async def handle_callback(callback):
    global _pending_action
    callback_id = callback.get("id")
    data = callback.get("data", "")
    msg = callback.get("message") or {}
    chat_id = str((msg.get("chat") or {}).get("id", ""))
    print(f"🔘 Callback received: {data!r} | chat: {chat_id}")

    if chat_id != str(TELEGRAM_CHAT_ID):
        await answer_callback(callback_id, "Unauthorized")
        return
    # Acknowledge tap quickly so Telegram stops the spinner.
    await answer_callback(callback_id)

    if data == "menu:home":
        _pending_action = None
        await send_notification("🏠 Pameet main menu", main_keyboard())
    elif data == "menu:alerts":
        await send_notification("🔔 Alert settings", alerts_keyboard())
    elif data == "menu:profile":
        await show_profile()
    elif data.startswith("meeting:"):
        await run_meeting_action(data.split(":", 1)[1])
    elif data == "alerts:list":
        await show_watch_list()
    elif data == "alerts:add":
        if get_config().get("locked"):
            await send_notification("🔒 Unlock settings before editing.", alerts_keyboard())
        else:
            _pending_action = "add_keyword"
            await send_notification("Send the keyword or phrase to add (Tamil, English or Tanglish).")
    elif data == "alerts:remove":
        await show_remove_keyboard()
    elif data.startswith("alerts:remove:"):
        try:
            await handle_watch_remove(int(data.rsplit(":", 1)[1]))
        except ValueError:
            await send_notification("Invalid selection.", alerts_keyboard())
    elif data == "alerts:lock":
        lock_config()
        await send_notification("🔒 Settings locked.", alerts_keyboard())
    elif data == "alerts:unlock":
        unlock_config()
        await send_notification("🔓 Settings unlocked.", alerts_keyboard())
    elif data == "input:chat":
        _pending_action = "chat"
        await send_notification("💬 Type the message to send to Meet:")
    elif data == "input:speak":
        _pending_action = "speak"
        await send_notification("🔊 Send the text for Pameet to speak:")
    else:
        print("⚠️ Unhandled callback data:", data)
        await send_notification("That button action is not recognized. Use /menu.", main_keyboard())


async def handle_plain_text(message):
    global _pending_action
    action = _pending_action
    _pending_action = None
    print("📝 Plain text; pending action:", action)
    if action == "add_keyword":
        await handle_watch_add(message)
    elif action == "chat":
        await shared_state.outbound_chat_queue.put(message)
        await send_notification("📨 Message queued for Meet chat.", main_keyboard())
    elif action == "speak":
        await shared_state.speak_queue.put(message)
        await send_notification("🔊 Voice message queued.", main_keyboard())
    else:
        await _handle_command(message)


async def listen_for_telegram_replies():
    if not TELEGRAM_TOKEN:
        raise RuntimeError("TELEGRAM_TOKEN missing in .env")
    if not TELEGRAM_CHAT_ID:
        raise RuntimeError("TELEGRAM_CHAT_ID missing in .env")

    print("📱 Pameet Telegram dashboard online...")
    print("🧾 Configured chat ID:", TELEGRAM_CHAT_ID)
    offset = None
    timeout = httpx.Timeout(35.0, connect=8.0)

    async with httpx.AsyncClient(timeout=timeout) as client:
        while True:
            try:
                # Important: Telegram expects allowed_updates as ONE JSON string.
                params = {"timeout": 25, "allowed_updates": json.dumps(["message", "callback_query"])}
                if offset is not None:
                    params["offset"] = offset
                response = await client.get(f"{API_ROOT}/getUpdates", params=params)
                if response.is_error:
                    print("❌ getUpdates:", response.status_code, response.text)
                response.raise_for_status()
                payload = response.json()
                if not payload.get("ok"):
                    print("getUpdates returned:", payload)
                    await asyncio.sleep(3)
                    continue

                for update in payload.get("result", []):
                    offset = update["update_id"] + 1
                    callback = update.get("callback_query")
                    if callback:
                        print("🔘 Button event received:", callback.get("data"))
                        await handle_callback(callback)
                        continue

                    msg = update.get("message") or update.get("edited_message") or {}
                    chat_id = str((msg.get("chat") or {}).get("id", ""))
                    text = (msg.get("text") or "").strip()
                    print(f"📩 Message received | chat={chat_id} | text={text!r}")
                    if chat_id != str(TELEGRAM_CHAT_ID):
                        print("⛔ Ignoring unconfigured chat.")
                        continue
                    if text:
                        await handle_plain_text(text)

            except asyncio.CancelledError:
                raise
            except httpx.TimeoutException:
                continue
            except httpx.HTTPStatusError as exc:
                print("Telegram HTTP error:", exc.response.status_code, exc.response.text)
                if exc.response.status_code == 409:
                    print("⚠️ 409 conflict: STOP other Pameet/bot polling processes; run only one instance.")
                await asyncio.sleep(5)
            except Exception as exc:
                print("Telegram listener error:", repr(exc))
                await asyncio.sleep(3)
