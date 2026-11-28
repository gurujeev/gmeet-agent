
import asyncio
import time

from alert_manager import detect_alerts
from telegram_agent import send_notification
from agent_core import shared_state


# Avoid sending repeated alerts for the same speaker and keyword.
_alert_cooldowns = {}
ALERT_COOLDOWN_SECONDS = 25


# Verified from your actual Google Meet DOM
OBSERVER_JS = r"""
(() => {
    if (window.__pameetObserverInstalled) return;

    window.__pameetObserverInstalled = true;
    window.__pameetEvents = [];

    const REGION_SELECTOR =
        '[role="region"][aria-label="Captions"]';

    const SPEAKER_SELECTOR = "span.NWpY1d";
    const CAPTION_SELECTOR = "div.ygicle.VbkSUe";

    const pending = new WeakMap();
    const seen = new Set();

    function push(speaker, text) {
        speaker = (speaker || "Unknown").trim();
        text = (text || "").replace(/\s+/g, " ").trim();

        if (!text || !speaker || speaker === "Unknown") return;

        const key = speaker + "|" + text;

        if (seen.has(key)) return;

        seen.add(key);

        if (seen.size > 1000) {
            seen.clear();
        }

        window.__pameetEvents.push({
            speaker,
            text,
            source: "caption"
        });

        if (window.__pameetEvents.length > 200) {
            window.__pameetEvents.shift();
        }
    }

    function scanCaptions() {
        const region = document.querySelector(REGION_SELECTOR);

        if (!region) return;

        for (const row of region.children) {
            const speakerElement =
                row.querySelector(SPEAKER_SELECTOR);

            const captionElement =
                row.querySelector(CAPTION_SELECTOR);

            if (!speakerElement || !captionElement) continue;

            const speaker = speakerElement.innerText.trim();
            const caption = captionElement.innerText.trim();

            if (!speaker || !caption) continue;

            const previous = pending.get(row);

            if (
                previous &&
                previous.speaker === speaker &&
                previous.text === caption
            ) {
                continue;
            }

            if (previous && previous.timer) {
                clearTimeout(previous.timer);
            }

            const entry = {
                speaker,
                text: caption,
                timer: null
            };

            entry.timer = setTimeout(() => {
                push(entry.speaker, entry.text);
                pending.delete(row);
            }, 1200);

            pending.set(row, entry);
        }
    }

    const observer = new MutationObserver(() => {
        scanCaptions();
    });

    observer.observe(document.body, {
        childList: true,
        subtree: true,
        characterData: true
    });

    window.__pameetObserver = observer;

    scanCaptions();

    console.log("Pameet live caption observer installed.");
})();
"""


def should_send_alert(alert, speaker):
    """Apply a cooldown to repeated keyword alerts."""

    key = (
        alert["type"],
        alert["keyword"].casefold(),
        speaker.casefold()
    )

    current_time = time.monotonic()
    last_sent = _alert_cooldowns.get(key, 0)

    if current_time - last_sent < ALERT_COOLDOWN_SECONDS:
        return False

    _alert_cooldowns[key] = current_time
    return True


async def process_caption_alerts(speaker, caption):
    """Detect personal mentions and custom keywords."""

    alerts = detect_alerts(caption)

    for alert in alerts:

        if not should_send_alert(alert, speaker):
            continue

        alert_type = alert["type"]
        keyword = alert["keyword"]
        score = alert["score"]

        message = (
            "🚨 PAMEET ALERT\n\n"
            f"Type: {alert_type}\n"
            f"Keyword: {keyword}\n"
            f"Match score: {score}%\n\n"
            f"Speaker: {speaker}\n"
            f"Caption: {caption}"
        )

        print(
            f"🚨 ALERT: {alert_type} | "
            f"{keyword} | Score: {score}%"
        )

        await send_notification(message)


async def monitor_meeting_content(page):
    print("🎙 Pameet caption scraper started.")

    try:
        await page.evaluate(OBSERVER_JS)

    except Exception as exc:
        print(
            "Could not install caption observer:",
            repr(exc)
        )
        return

    while shared_state.meeting_active:

        try:
            events = await page.evaluate("""() => {
                const items = window.__pameetEvents || [];
                window.__pameetEvents = [];
                return items;
            }""")

            for item in events:

                speaker = item.get("speaker", "Unknown")
                text = item.get("text", "")
                source = item.get("source", "caption")

                added = shared_state.add_transcript(
                    speaker,
                    text,
                    source
                )

                if not added:
                    continue

                print(f"[{source}] {speaker}: {text}")

                # Personal and custom keyword detection.
                await process_caption_alerts(
                    speaker,
                    text
                )

        except asyncio.CancelledError:
            raise

        except Exception as exc:
            print(
                "Caption monitor warning:",
                repr(exc)
            )

        await asyncio.sleep(0.5)
