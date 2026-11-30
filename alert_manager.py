import re
from thefuzz import fuzz

from user_profile import get_config, get_identity_words
from language_processor import normalize_text, get_keyword_variants


def is_keyword_match(keyword, caption, threshold=88):
    """Match a keyword/alias against a mixed Tamil-English caption."""
    caption_normalized = normalize_text(caption)
    if not caption_normalized:
        return False, 0, ""

    best_score = 0
    best_variant = ""

    for variant in get_keyword_variants(keyword):
        if not variant:
            continue

        # Short words need exact word-boundary matching to avoid false alerts.
        if len(variant) <= 3:
            pattern = r"(?<!\w)" + re.escape(variant) + r"(?!\w)"
            if re.search(pattern, caption_normalized, flags=re.UNICODE):
                return True, 100, variant
            continue

        # Exact phrase match first.
        if variant in caption_normalized:
            return True, 100, variant

        # Fuzzy match handles minor ASR spelling/transcription errors.
        score = fuzz.partial_ratio(variant, caption_normalized)
        if score > best_score:
            best_score = score
            best_variant = variant

    return best_score >= threshold, best_score, best_variant


def detect_alerts(caption, threshold=88):
    """Detect personal mentions and custom keywords in Tamil/English/Tanglish."""
    config = get_config()
    alerts = config.get("alerts", {})

    if not alerts.get("enabled", True):
        return []

    detected = []
    seen = set()

    def check_words(words, alert_type):
        for word in words:
            matched, score, matched_as = is_keyword_match(
                word, caption, threshold
            )
            key = (alert_type, str(word).casefold())
            if matched and key not in seen:
                seen.add(key)
                detected.append({
                    "type": alert_type,
                    "keyword": word,
                    "matched_as": matched_as,
                    "score": score,
                })

    if alerts.get("personal_mentions", True):
        check_words(get_identity_words(), "PERSONAL_MENTION")

    check_words(
        alerts.get("custom_keywords", []),
        "CUSTOM_KEYWORD"
    )

    return detected

