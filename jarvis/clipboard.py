"""Copy with a system tool, for terminals that ignore the usual copy sequence."""

import os
import shutil
import subprocess
import sys


def _command() -> list[str] | None:
    if sys.platform == "darwin":
        options = [["pbcopy"]]
    elif os.environ.get("WAYLAND_DISPLAY"):
        options = [["wl-copy"]]
    elif os.environ.get("DISPLAY"):
        options = [["xclip", "-selection", "clipboard"], ["xsel", "--clipboard", "--input"]]
    else:
        options = []
    return next((command for command in options if shutil.which(command[0])), None)


def copy_native(text: str) -> bool:
    command = _command()
    if command is None:
        return False
    try:
        subprocess.run(
            command,
            input=text.encode(),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=2,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return True
