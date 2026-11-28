import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip()

CHROME_CDP_URL = os.getenv("CHROME_CDP_URL", "http://127.0.0.1:9222").strip()
SCREENSHOT_DIR = BASE_DIR / "screenshots"
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

ALERT_KEYWORDS = [
    "guru", "jarvis", "குரு", "sollunga", "சொல்லுங்க", "answer", "பதில்"
]

# Optional: exact SDL/pygame playback-device name.
# For VB-CABLE, choose the playback endpoint usually named "CABLE Input".
TTS_OUTPUT_DEVICE = os.getenv("TTS_OUTPUT_DEVICE", "").strip()
