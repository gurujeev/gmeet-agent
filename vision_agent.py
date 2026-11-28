import asyncio
import time
from config import SCREENSHOT_DIR
from agent_core import shared_state
from telegram_agent import send_photo, send_notification

async def monitor_presentation_screenshots(page):
    """Wait for /screenshot requests, save the current Meet tab and send it."""
    print("👁 Screenshot agent ready. Use /screenshot in Telegram.")
    while shared_state.meeting_active:
        try:
            await asyncio.wait_for(shared_state.screenshot_queue.get(), timeout=1.0)
        except asyncio.TimeoutError:
            continue

        try:
            filename = SCREENSHOT_DIR / f"meet_{int(time.time())}.png"
            await page.screenshot(path=str(filename), full_page=False)
            await send_photo(str(filename), "📸 Pameet current Google Meet screen")
            print("Screenshot saved:", filename)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            print("Screenshot capture error:", repr(exc))
            await send_notification(f"❌ Screenshot failed: {exc}")
