"""The "open ..." command. Only http and https, and only when the user asks."""

import os
import re
import shutil
import subprocess
import sys
import webbrowser
from urllib.parse import urlsplit

SITES = {
    "google": "https://www.google.com/",
    "youtube": "https://www.youtube.com/",
    "github": "https://github.com/",
    "gmail": "https://mail.google.com/",
    "wikipedia": "https://www.wikipedia.org/",
    "maps": "https://www.google.com/maps",
    "google maps": "https://www.google.com/maps",
    "stack overflow": "https://stackoverflow.com/",
    "stackoverflow": "https://stackoverflow.com/",
}
_SPOKEN = re.compile(
    r"(?:(?:hey|ok|okay)\s+)?(?:jarvis\s*,?\s+)?(?:(?:can|could)\s+you\s+)?(?:please\s+)?open\s+(.+?)(?:\s+please)?[.!?]*",
    re.IGNORECASE,
)
_SCHEME = re.compile(r"[a-z][a-z0-9+.-]*:(?!\d+(?:/|$))", re.IGNORECASE)


def resolve(target: str) -> str:
    """Turn a site name or address into a safe web address, or raise ValueError."""
    target = target.strip()
    if known := SITES.get(target.lower()):
        return known
    if any(c.isspace() or not c.isprintable() for c in target) or "\\" in target:
        raise ValueError(f"I do not know the site “{target}”. Try a full address like example.com.")
    url = target if _SCHEME.match(target) else f"https://{target}"
    try:
        parts = urlsplit(url)
        host, _ = parts.hostname or "", parts.port
    except ValueError:
        raise ValueError("That is not a valid web address.") from None
    if parts.scheme.lower() not in ("http", "https"):
        raise ValueError("Only http and https addresses can be opened.")
    if "@" in parts.netloc:
        raise ValueError("Addresses with a user name or password are not opened.")
    if not host or not ("." in host.strip(".") or ":" in host or host == "localhost"):
        names = ", ".join(name for name in SITES if name not in ("google maps", "stackoverflow"))
        raise ValueError(f"I do not know the site “{target}”. Known: {names}, or a full address.")
    return url


def spoken_target(text: str) -> str | None:
    """The target of a plain "open google" sentence, or None if it is a normal question."""
    match = _SPOKEN.fullmatch(text.strip())
    if not match:
        return None
    target = match[1].strip()
    if target.lower() in SITES or (" " not in target and _SCHEME.match(target)):
        return target
    if re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z]{2,}(?::\d+)?(?:/\S*)?", target, re.IGNORECASE):
        return target
    return None


def open_url(url: str) -> bool:
    """Open an address that came from resolve()."""
    opener = shutil.which("xdg-open") if sys.platform.startswith("linux") else None
    if opener and (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        # Started here and not by webbrowser, so that its messages cannot damage the screen.
        subprocess.Popen(
            [opener, url],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return True
    return webbrowser.open(url)
