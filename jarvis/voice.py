"""Speech in and out. The audio work runs in a separate process (voice_worker.py).

That way it can be stopped at any moment, it cannot freeze or crash the window,
and the messages audio libraries print cannot damage the screen.
"""

import asyncio
import ctypes.util
import json
import re
import sys
from collections.abc import Callable
from importlib.util import find_spec
from pathlib import Path

from jarvis.config import Settings, clean

INSTALL_HINT = "Voice is not installed. See “Voice” in the README."
_WORKER = Path(__file__).with_name("voice_worker.py")


class VoiceError(Exception):
    """A problem described in words the user can act on."""


def speakable(text: str) -> str:
    """Drop the Markdown signs that sound bad when read aloud."""
    text = re.sub(r"```.*?(```|\Z)", " (code, see the screen) ", text, flags=re.DOTALL)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"https?://\S+", "link", text)
    text = re.sub(r"^\s*(#{1,6}|[-*+>])\s+", "", text, flags=re.MULTILINE)
    return re.sub(r"[*`|]|__|~~", "", text).strip()


class Voice:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def speak_problem(self) -> str:
        """Why spoken replies cannot work, or ''."""
        if find_spec("pyttsx3") is None:
            return INSTALL_HINT
        if sys.platform.startswith("linux") and not (
            ctypes.util.find_library("espeak-ng") or ctypes.util.find_library("espeak")
        ):
            return "Spoken replies need the system package espeak-ng."
        return ""

    def listen_problem(self) -> str:
        """Why voice input cannot work, or ''. A missing microphone shows up on first use."""
        if find_spec("speech_recognition") is None or find_spec("pyaudio") is None:
            return INSTALL_HINT
        return ""

    async def speak(self, text: str) -> None:
        if problem := self.speak_problem():
            raise VoiceError(problem)
        if text := speakable(text):
            await self._run("speak", text, lambda event: None)

    async def listen(self, wake: bool, on_event: Callable[[str], None]) -> str:
        """Return what the user said. With wake=True, wait for the wake word first."""
        if problem := self.listen_problem():
            raise VoiceError(problem)
        return clean(await self._run("wake" if wake else "listen", "", on_event)).strip()

    async def _run(self, mode: str, text: str, on_event: Callable[[str], None]) -> str:
        request = {
            "mode": mode,
            "text": text,
            "voice": self.settings.voice,
            "rate": self.settings.rate,
            "language": self.settings.language,
            "wake_word": self.settings.wake_word,
        }
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-P",  # never import modules from the current folder
            str(_WORKER),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            process.stdin.write(json.dumps(request).encode() + b"\n")
            process.stdin.close()
            async for line in process.stdout:
                try:
                    event = json.loads(line)
                    name, value = event["event"], str(event.get("text", ""))
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue  # something an audio library printed
                if name == "error":
                    raise VoiceError(clean(value))
                if name in ("text", "done"):
                    return value
                on_event(name)
            raise VoiceError("The voice helper stopped unexpectedly. Run `jarvis doctor`.")
        finally:
            if process.returncode is None:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
            await process.wait()
