"""Settings, API key and file locations."""

import json
import os
import re
import tempfile
from dataclasses import asdict, dataclass, fields
from pathlib import Path

DEFAULT_MODEL = "gemini-3.8-flash"
KEY_VARIABLES = ("GEMINI_API_KEY", "GOOGLE_API_KEY")
MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,99}")

# Control characters could drive the terminal; bidi overrides could disguise a link.
_UNSAFE = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")


def clean(text: str) -> str:
    """Make untrusted text safe to show. Newlines and tabs stay."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Lone surrogates cannot be written to a file or terminal.
    return _UNSAFE.sub("", text).encode("utf-8", "replace").decode("utf-8")


def _xdg(variable: str, fallback: str) -> Path:
    value = os.environ.get(variable, "")
    # The XDG standard says relative paths must be ignored.
    base = Path(value) if os.path.isabs(value) else Path.home() / fallback
    return base / "jarvis"


def config_dir() -> Path:
    return _xdg("XDG_CONFIG_HOME", ".config")


def data_dir() -> Path:
    return _xdg("XDG_DATA_HOME", ".local/share")


def write_private(path: Path, text: str) -> None:
    """Replace a file in one step, readable only by its owner."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")  # mode 0600
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            file.write(text)
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


@dataclass
class Settings:
    model: str = DEFAULT_MODEL
    speak: bool = False
    voice: str = ""  # part of a system voice name; empty = automatic
    rate: int = 180  # words per minute
    language: str = "en-US"  # speech recognition language
    wake_word: str = "jarvis"
    max_messages: int = 40  # how much of the current chat is sent to Gemini

    def save(self) -> None:
        write_private(config_dir() / "config.json", json.dumps(asdict(self), indent=2) + "\n")


def load_settings() -> tuple[Settings, str]:
    """Return the settings and a warning ('' when all is well)."""
    settings, warning = Settings(), ""
    path = config_dir() / "config.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("not a JSON object")
        wrong = []
        for field in fields(Settings):
            if field.name not in data:
                continue
            value = data[field.name]
            if type(value) is type(field.default):
                setattr(settings, field.name, value)
            else:
                wrong.append(field.name)
        if wrong:
            warning = f"Ignored wrong values in {path}: {', '.join(wrong)}"
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as error:
        warning = f"Could not read {path}, using defaults ({error})"
    if not MODEL_NAME.fullmatch(settings.model):
        settings.model = DEFAULT_MODEL
    settings.wake_word = settings.wake_word.strip().lower() or "jarvis"
    settings.max_messages = max(1, settings.max_messages)
    settings.rate = min(500, max(50, settings.rate))
    return settings, warning


def key_path() -> Path:
    return config_dir() / "key"


def load_key() -> str:
    for variable in KEY_VARIABLES:
        if value := os.environ.get(variable, "").strip():
            return value
    try:
        return key_path().read_text(encoding="utf-8").strip()
    except (OSError, ValueError):
        return ""


def key_source() -> str:
    """Say where the key comes from, never the key itself."""
    for variable in KEY_VARIABLES:
        if os.environ.get(variable, "").strip():
            return f"environment variable {variable}"
    return str(key_path()) if load_key() else ""


def save_key(key: str) -> None:
    key = key.strip()
    if not key or not key.isascii() or not key.isprintable() or " " in key:
        raise ValueError("That does not look like an API key.")
    write_private(key_path(), key + "\n")
