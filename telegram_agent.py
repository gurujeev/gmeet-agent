
import asyncio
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

API_ROOT = (
    f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"
    if TELEGRAM_TOKEN else ""
)


async def send_notification(message: str):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram is not configured. Message:", message)
        return

    chunks = [
        message[i:i + 3900]
        for i in range(0, len(message), 3900)
    ] or [""]

    async with httpx.AsyncClient(timeout=25.0) as client:
        for chunk in chunks:
            try:
                response = await client.post(
                    f"{API_ROOT}/sendMessage",
                    json={
                        "chat_id": TELEGRAM_CHAT_ID,
                        "text": chunk,
                    },
                )
                response.raise_for_status()

                payload = response.json()
                if not payload.get("ok"):
                    print("Telegram send error:", payload)

            except Exception as exc:
                print("Telegram notification error:", repr(exc))
                break


async def send_photo(
    photo_path: str,
    caption: str = "Pameet meeting screenshot"
):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print(
            "Telegram is not configured; screenshot saved at:",
            photo_path
        )
        return

    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            with open(photo_path, "rb") as photo:
                response = await client.post(
                    f"{API_ROOT}/sendPhoto",
                    data={
                        "chat_id": TELEGRAM_CHAT_ID,
                        "caption": caption[:900],
                    },
                    files={
                        "photo": (
                            os.path.basename(photo_path),
                            photo,
                            "image/png",
                        )
                    },
                )

            response.raise_for_status()

            if not response.json().get("ok"):
                print("Telegram photo error:", response.json())

    except Exception as exc:
        print("Telegram photo upload error:", repr(exc))


async def show_profile():
    config = get_config()
    profile = config["profile"]

    name = profile.get("name") or "Not set"
    nicknames = profile.get("nicknames", [])
    positions = profile.get("positions", [])

    custom_keywords = config["alerts"].get(
        "custom_keywords", []
    )

    identity = get_identity_words()

    message = (
        "👤 Pameet User Profile\n\n"
        f"Name: {name}\n"
        f"Nicknames: {', '.join(nicknames) if nicknames else 'None'}\n"
        f"Positions: {', '.join(positions) if positions else 'None'}\n\n"
        f"Identity words: {', '.join(identity) if identity else 'None'}\n"
        f"Custom keywords: {', '.join(custom_keywords) if custom_keywords else 'None'}\n\n"
        f"Configuration locked: {'Yes 🔒' if config['locked'] else 'No 🔓'}"
    )

    await send_notification(message)


async def handle_watch_command(argument: str):
    parts = argument.split(maxsplit=1)

    if not parts:
        await send_notification(
            "📌 Watch commands\n\n"
            "/watch list\n"
            "/watch add keyword\n"
            "/watch remove keyword\n"
            "/watch lock\n"
            "/watch unlock"
        )
        return

    action = parts[0].lower()
    keyword = parts[1].strip() if len(parts) > 1 else ""

    config = get_config()
    current_keywords = config["alerts"].get(
        "custom_keywords", []
    )

    if action == "list":
        identity = get_identity_words()

        message = (
            "👀 Pameet Watch List\n\n"
            "Personal identity words:\n"
            + (
                "\n".join(f"• {word}" for word in identity)
                if identity else "None"
            )
            + "\n\nCustom keywords:\n"
            + (
                "\n".join(f"• {word}" for word in current_keywords)
                if current_keywords else "None"
            )
        )

        await send_notification(message)

    elif action == "add":
        if not keyword:
            await send_notification(
                "Usage: /watch add Assignment"
            )
            return

        if config["locked"]:
            await send_notification(
                "🔒 Configuration is locked. Use /watch unlock first."
            )
            return

        if any(
            item.casefold() == keyword.casefold()
            for item in current_keywords
        ):
            await send_notification(
                f"⚠️ '{keyword}' is already in your watch list."
            )
            return

        current_keywords.append(keyword)

        try:
            update_keywords(current_keywords)
            await send_notification(
                f"✅ Added '{keyword}' to your custom watch list."
            )
        except Exception as exc:
            await send_notification(
                f"❌ Could not add keyword: {exc}"
            )

    elif action == "remove":
        if not keyword:
            await send_notification(
                "Usage: /watch remove Assignment"
            )
            return

        if config["locked"]:
            await send_notification(
                "🔒 Configuration is locked. Use /watch unlock first."
            )
            return

        updated_keywords = [
            item for item in current_keywords
            if item.casefold() != keyword.casefold()
        ]

        if len(updated_keywords) == len(current_keywords):
            await send_notification(
                f"⚠️ '{keyword}' was not found in custom keywords."
            )
            return

        try:
            update_keywords(updated_keywords)
            await send_notification(
                f"🗑️ Removed '{keyword}' from your custom watch list."
            )
        except Exception as exc:
            await send_notification(
                f"❌ Could not remove keyword: {exc}"
            )

    elif action == "lock":
        lock_config()
        await send_notification(
            "🔒 Pameet configuration locked."
        )

    elif action == "unlock":
        unlock_config()
        await send_notification(
            "🔓 Pameet configuration unlocked."
        )

    else:
        await send_notification(
            "Unknown watch command. Send /watch for help."
        )


async def _handle_command(message: str):
    parts = message.split(maxsplit=1)

    command = parts[0].lower().split("@")[0]
    argument = parts[1].strip() if len(parts) > 1 else ""

    if command in ("/start", "/help"):
        await send_notification(
            "🤖 Pameet Commands\n\n"
            "📋 Meeting commands\n"
            "/summary - Gemini meeting summary\n"
            "/transcript - Full captured transcript\n"
            "/last 10 - Recent transcript lines\n"
            "/speakers - Speaker labels\n"
            "/screenshot - Capture Meet screenshot\n\n"
            "💬 Communication\n"
            "/chat your message - Send text to Meet chat\n"
            "/speak your text - Tamil TTS on this PC\n\n"
            "👤 Profile and alerts\n"
            "/profile - Show your profile\n"
            "/watch - Show watch commands\n"
            "/watch list - Show alert keywords\n"
            "/watch add keyword - Add keyword\n"
            "/watch remove keyword - Remove keyword\n"
            "/watch lock - Lock configuration\n"
            "/watch unlock - Unlock configuration"
        )

    elif command == "/profile":
        await show_profile()

    elif command == "/watch":
        await handle_watch_command(argument)

    elif command == "/summary":
        await send_notification(
            "📝 Generating meeting summary with Gemini..."
        )

        try:
            summary = await asyncio.to_thread(
                summarize_meeting,
                shared_state.transcript_log
            )

            await send_notification(
                "📝 Pameet Summary\n\n" + summary
            )

        except Exception as exc:
            await send_notification(
                f"❌ Summary failed: {exc}"
            )

    elif command == "/transcript":
        if not shared_state.transcript_log:
            await send_notification(
                "No transcript captured yet. Turn on Google Meet captions."
            )
        else:
            await send_notification(
                "📄 Full captured transcript\n\n"
                + "\n".join(shared_state.transcript_log)
            )

    elif command == "/last":
        try:
            count = max(
                1,
                min(int(argument or "10"), 50)
            )
        except ValueError:
            count = 10

        lines = shared_state.transcript_log[-count:]

        await send_notification(
            "🕘 Last transcript lines\n\n"
            + (
                "\n".join(lines)
                if lines else "No transcript yet."
            )
        )

    elif command == "/speakers":
        names = sorted(shared_state.speakers)

        await send_notification(
            "👥 Speaker labels captured\n"
            + (
                "\n".join(f"• {name}" for name in names)
                if names else "No speaker labels yet."
            )
        )

    elif command == "/screenshot":
        await shared_state.screenshot_queue.put(True)

        await send_notification(
            "📸 Screenshot requested. "
            "Pameet will send it if the Meet tab is available."
        )

    elif command == "/chat":
        if not argument:
            await send_notification(
                "Usage: /chat your message"
            )
        else:
            await shared_state.outbound_chat_queue.put(argument)

            await send_notification(
                "📨 Queued for Meet chat."
            )

    elif command == "/speak":
        if not argument:
            await send_notification(
                "Usage: /speak text to speak"
            )
        else:
            await shared_state.speak_queue.put(argument)

            await send_notification(
                "🔊 Tamil voice message queued."
            )

    else:
        await send_notification(
            "Unknown command. Send /help to see available commands."
        )


async def listen_for_telegram_replies():
    if not TELEGRAM_TOKEN:
        raise RuntimeError("TELEGRAM_TOKEN missing in .env")

    if not TELEGRAM_CHAT_ID:
        raise RuntimeError("TELEGRAM_CHAT_ID missing in .env")

    print("📱 Telegram listener online...")

    offset = None
    timeout = httpx.Timeout(35.0, connect=8.0)

    async with httpx.AsyncClient(timeout=timeout) as client:
        while True:
            try:
                params = {"timeout": 25}

                if offset is not None:
                    params["offset"] = offset

                response = await client.get(
                    f"{API_ROOT}/getUpdates",
                    params=params
                )

                response.raise_for_status()
                payload = response.json()

                if not payload.get("ok"):
                    print(
                        "Telegram getUpdates error:",
                        payload
                    )
                    await asyncio.sleep(3)
                    continue

                for update in payload.get("result", []):
                    offset = update["update_id"] + 1

                    msg = (
                        update.get("message")
                        or update.get("edited_message")
                        or {}
                    )

                    chat_id = str(
                        (msg.get("chat") or {}).get("id", "")
                    )

                    # Only accept messages from the configured owner chat.
                    if chat_id != str(TELEGRAM_CHAT_ID):
                        continue

                    message = (msg.get("text") or "").strip()

                    if message:
                        await _handle_command(message)

            except asyncio.CancelledError:
                raise

            except httpx.TimeoutException:
                continue

            except Exception as exc:
                print(
                    "Telegram listener error:",
                    repr(exc)
                )
                await asyncio.sleep(3)
