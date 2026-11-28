import asyncio
from collections import deque
from datetime import datetime

class SharedMeetingState:
    def __init__(self):
        self.meeting_active = False
        self.transcript_log = []
        self.transcript_entries = deque(maxlen=5000)
        self.speakers = set()
        self.links_shared = []
        self.outbound_chat_queue = asyncio.Queue()
        self.speak_queue = asyncio.Queue()
        self.screenshot_queue = asyncio.Queue()

    def add_transcript(self, speaker: str, text: str, source: str = "caption"):
        text = " ".join((text or "").split()).strip()
        speaker = (speaker or "Unknown").strip() or "Unknown"
        if not text:
            return False

        # Avoid consecutive duplicate caption updates.
        if self.transcript_entries:
            last = self.transcript_entries[-1]
            if last["speaker"] == speaker and last["text"] == text:
                return False

        entry = {
            "time": datetime.now().astimezone().strftime("%H:%M:%S"),
            "speaker": speaker,
            "text": text,
            "source": source,
        }
        self.transcript_entries.append(entry)
        self.transcript_log.append(f'[{entry["time"]}] {speaker}: {text}')
        self.speakers.add(speaker)
        return True

shared_state = SharedMeetingState()
