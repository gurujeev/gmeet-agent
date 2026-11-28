from google import genai
from config import GEMINI_API_KEY, GEMINI_MODEL

_client = None

def _get_client():
    global _client
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is missing. Add it to your .env file.")
    if _client is None:
        _client = genai.Client(api_key=GEMINI_API_KEY)
    return _client

def summarize_meeting(transcript_list):
    """Create an evidence-grounded summary from the captured transcript."""
    lines = list(transcript_list or [])
    if not lines:
        return "No meeting transcript has been captured yet."

    transcript = "\n".join(str(line) for line in lines[-2500:])
    prompt = f"""
You are Pameet, a careful meeting assistant.
Summarize only information supported by the transcript below.
Do not invent decisions, owners, dates, or action items. If a detail is unclear,
say it is unclear. Write in clear, simple English. Preserve Tamil phrases
when they carry meaning.

Use these headings:
1. Meeting overview
2. Main discussion points
3. Decisions confirmed
4. Action items (include owner only when explicitly stated)
5. Questions / pending items

TRANSCRIPT:
{transcript}
"""
    response = _get_client().models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
    )
    result = (getattr(response, "text", None) or "").strip()
    return result or "Gemini returned an empty summary."
