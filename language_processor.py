import re
import unicodedata

# Known Tamil-script and Tanglish variants for common meeting terms.
# Add project-specific vocabulary here as you discover it in meetings.
BUILTIN_ALIASES = {
    "guru": ["குரு", "குரூ", "guruu"],
    "assignment": [
        "அசைன்மென்ட்", "அசைன்மெண்ட்", "assigment",
        "assignement", "assignment work"
    ],
    "deadline": [
        "டெட்லைன்", "கடைசி தேதி", "kadaisi thethi",
        "kadaisi date", "last date"
    ],
    "presentation": [
        "பிரசன்டேஷன்", "பிரசண்டேஷன்",
        "presentation", "present panra"
    ],
    "meeting": ["மீட்டிங்", "meet", "meeting"],
    "project": ["ப்ராஜெக்ட்", "புராஜெக்ட்", "project"],
    "explain": ["எக்ஸ்ப்ளைன்", "விளக்குங்க", "vilakkunga", "explain pannunga"],
}


def normalize_text(text):
    """Normalize English, Tamil Unicode and mixed-script caption text."""
    text = unicodedata.normalize("NFC", str(text or "")).casefold()
    text = text.replace("\u200c", "").replace("\u200d", "")
    text = re.sub(r"[“”‘’`]", "'", text)
    text = re.sub(r"[^\w\s'-]", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()


def get_keyword_variants(keyword):
    """Return the saved keyword plus known Tamil/Tanglish aliases."""
    normalized = normalize_text(keyword)
    variants = [normalized]

    # Match aliases by canonical English keyword.
    aliases = BUILTIN_ALIASES.get(normalized, [])
    variants.extend(normalize_text(item) for item in aliases)

    # If the saved keyword itself is a known alias, include its canonical group.
    for canonical, values in BUILTIN_ALIASES.items():
        normalized_values = [normalize_text(value) for value in values]
        if normalized == canonical or normalized in normalized_values:
            variants.append(canonical)
            variants.extend(normalized_values)

    # Preserve order and remove duplicates.
    return list(dict.fromkeys(item for item in variants if item))
