
import re
from thefuzz import fuzz

from user_profile import get_config, get_identity_words


def normalize_text(text):
    """Normalize text before matching."""
    text = (text or "").casefold()
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def is_keyword_match(keyword, caption, threshold=88):
    keyword = normalize_text(keyword)
    caption = normalize_text(caption)

    if not keyword or not caption:
        return False, 0

    # Exact matching works better for short words.
    if len(keyword) <= 3:
        pattern = r"(?<!\w)" + re.escape(keyword) + r"(?!\w)"
        matched = re.search(pattern, caption) is not None
        return matched, 100 if matched else 0

    # First check exact phrase matching.
    if keyword in caption:
        return True, 100

    # Fuzzy matching for longer words and phrases.
    score = fuzz.partial_ratio(keyword, caption)

    return score >= threshold, score


def detect_alerts(caption):
    config = get_config()

    alerts = config["alerts"]

    if not alerts.get("enabled", True):
        return []

    detected = []

    # Personal name, nicknames and positions.
    if alerts.get("personal_mentions", True):
        for word in get_identity_words():
            matched, score = is_keyword_match(word, caption)

            if matched:
                detected.append({
                    "type": "PERSONAL_MENTION",
                    "keyword": word,
                    "score": score
                })

    # Custom alert keywords.
    for word in alerts.get("custom_keywords", []):
        matched, score = is_keyword_match(word, caption)

        if matched:
            detected.append({
                "type": "CUSTOM_KEYWORD",
                "keyword": word,
                "score": score
            })

    return detected

