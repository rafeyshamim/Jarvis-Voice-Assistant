import asyncio

import pytest

from jarvis.app import JarvisApp


class FakeAI:
    """Streams prepared pieces instead of calling Gemini."""

    def __init__(self, *pieces, error=None, hang=False):
        self.pieces, self.error, self.hang = pieces, error, hang
        self.seen = []

    async def stream(self, messages, model):
        self.seen.append(([(m.role, m.text) for m in messages], model))
        for piece in self.pieces:
            await asyncio.sleep(0)
            yield piece
        if self.hang:
            await asyncio.sleep(60)
        if self.error:
            raise self.error


class FakeVoice:
    def __init__(self, heard=(), problem=""):
        self.heard, self.problem, self.spoken = list(heard), problem, []

    def speak_problem(self):
        return self.problem

    listen_problem = speak_problem

    async def speak(self, text):
        self.spoken.append(text)

    async def listen(self, wake, on_event):
        on_event("waiting" if wake else "listening")
        if not self.heard:
            await asyncio.sleep(60)
        item = self.heard.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


@pytest.fixture(autouse=True)
def private_home(tmp_path, monkeypatch):
    """No test may touch the real home folder, key, clipboard, browser or network."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setattr("jarvis.app.copy_native", lambda text: True)
    return tmp_path


@pytest.fixture
def opened(monkeypatch):
    urls = []
    monkeypatch.setattr("jarvis.links.open_url", lambda url: urls.append(url) or True)
    return urls


@pytest.fixture
def make_app():
    def make(ai=None, voice=None, **options):
        return JarvisApp(
            ai=ai, voice=voice or FakeVoice(problem="Voice is not installed."), **options
        )

    return make
