
import json
from pathlib import Path


CONFIG_FILE = Path(__file__).resolve().parent / "user_config.json"


DEFAULT_CONFIG = {
    "profile": {
        "name": "",
        "nicknames": [],
        "positions": []
    },
    "alerts": {
        "personal_mentions": True,
        "custom_keywords": [],
        "enabled": True
    },
    "questions": {
        "notify_general": True,
        "notify_specific": True,
        "enabled": True
    },
    "locked": False
}


def load_config():
    """Load saved configuration or create default configuration."""

    if not CONFIG_FILE.exists():
        save_config(DEFAULT_CONFIG)
        return json.loads(json.dumps(DEFAULT_CONFIG))

    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

        # Preserve defaults when new settings are added later.
        config = json.loads(json.dumps(DEFAULT_CONFIG))

        for section in ("profile", "alerts", "questions"):
            if isinstance(data.get(section), dict):
                config[section].update(data[section])

        config["locked"] = bool(data.get("locked", False))

        return config

    except (json.JSONDecodeError, OSError) as error:
        raise RuntimeError(
            f"Could not load user configuration: {error}"
        ) from error


def save_config(config):
    """Save configuration safely using a temporary file."""

    temp_file = CONFIG_FILE.with_suffix(".tmp")

    with open(temp_file, "w", encoding="utf-8") as file:
        json.dump(config, file, indent=4, ensure_ascii=False)

    temp_file.replace(CONFIG_FILE)


def get_config():
    return load_config()


def update_profile(name=None, nicknames=None, positions=None):
    """Update personal identity information."""

    config = load_config()

    if config["locked"]:
        raise PermissionError("Configuration is locked.")

    if name is not None:
        config["profile"]["name"] = name.strip()

    if nicknames is not None:
        config["profile"]["nicknames"] = clean_list(nicknames)

    if positions is not None:
        config["profile"]["positions"] = clean_list(positions)

    save_config(config)


def update_keywords(keywords):
    """Replace custom alert keywords."""

    config = load_config()

    if config["locked"]:
        raise PermissionError("Configuration is locked.")

    config["alerts"]["custom_keywords"] = clean_list(keywords)

    save_config(config)


def clean_list(items):
    """Remove empty and duplicate values."""

    result = []
    seen = set()

    for item in items:
        value = str(item).strip()

        if not value:
            continue

        key = value.casefold()

        if key not in seen:
            result.append(value)
            seen.add(key)

    return result


def lock_config():
    config = load_config()
    config["locked"] = True
    save_config(config)


def unlock_config():
    config = load_config()
    config["locked"] = False
    save_config(config)


def is_locked():
    return load_config()["locked"]


def get_identity_words():
    """Return all personal identity words."""

    config = load_config()
    profile = config["profile"]

    words = []

    if profile["name"]:
        words.append(profile["name"])

    words.extend(profile["nicknames"])
    words.extend(profile["positions"])

    return clean_list(words)
