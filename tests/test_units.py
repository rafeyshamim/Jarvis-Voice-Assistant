import asyncio
import json
import stat
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import pytest
from google.genai import errors

from jarvis import cli, config, links
from jarvis.ai import AIError, Gemini, explain
from jarvis.config import Settings
from jarvis.history import Chat, History, Message
from jarvis.voice import Voice, VoiceError, speakable
from jarvis.voice_worker import choose_voice, split_wake


@pytest.mark.parametrize(
    "target, url",
    [
        ("Google", "https://www.google.com/"),
        ("example.com/a?b=c", "https://example.com/a?b=c"),
        ("http://localhost:3000/", "http://localhost:3000/"),
        ("localhost:3000", "https://localhost:3000"),
    ],
)
def test_resolve_accepts(target, url):
    assert links.resolve(target) == url


@pytest.mark.parametrize(
    "target",
    [
        "file:///etc/passwd", "FILE:/etc/passwd", "javascript:alert(1)", "javascript:1",
        "data:text/html,x",
        "https://google.com@evil.example/", "http://", "two words", "nonsense", "--help",
        "https://a.com\\@b.com", "https://a.com:99999", "ftp://a.com", "",
    ],
)  # fmt: skip
def test_resolve_rejects(target):
    with pytest.raises(ValueError):
        links.resolve(target)


@pytest.mark.parametrize(
    "text, target",
    [
        ("open google", "google"),
        ("Hey Jarvis, please open YouTube.", "YouTube"),
        ("can you open google maps", "google maps"),
        ("open example.org please", "example.org"),
        ("open file:///x", "file:///x"),
        ("open the door", None),
        ("how do I open google", None),
        ("open source", None),
    ],
)
def test_spoken_target(text, target):
    assert links.spoken_target(text) == target


def test_key_login_is_private(monkeypatch, capsys):
    monkeypatch.setattr("getpass.getpass", lambda prompt: " fake-key-123 ")
    assert cli.main(["login"]) == 0
    assert config.load_key() == "fake-key-123"
    assert stat.S_IMODE(config.key_path().stat().st_mode) == 0o600
    assert cli.main(["doctor"]) == 0
    monkeypatch.setenv("GOOGLE_API_KEY", "other-key")
    assert config.load_key() == "other-key"
    assert "GOOGLE_API_KEY" in config.key_source()
    assert cli.main(["logout"]) == 0
    assert not config.key_path().exists()
    assert "fake-key-123" not in capsys.readouterr().out


def test_empty_key_is_refused(monkeypatch):
    monkeypatch.setattr("getpass.getpass", lambda prompt: "")
    assert cli.main(["login"]) == 1
    assert not config.key_path().exists()


@pytest.mark.parametrize("content", ["{", "[]", '{"model": 5}', '{"model": "a b"}'])
def test_bad_settings_fall_back(content):
    path = config.config_dir() / "config.json"
    path.parent.mkdir(parents=True)
    path.write_text(content)
    settings, _ = config.load_settings()
    assert settings.model == config.DEFAULT_MODEL


def test_context_is_limited_and_alternates():
    messages = [Message("user", "unanswered")]
    for number in range(30):
        messages += [Message("user", f"q{number}"), Message("model", f"a{number}")]
    chat = Chat(messages=[*messages, Message("user", "now")])
    context = chat.context(10)
    assert context[0].role == "user" and context[-1].text == "now"
    assert len(context) <= 10
    assert "unanswered" not in [m.text for m in chat.context(1000)]
    assert [m.text for m in chat.context(1000, max_chars=1)] == ["now"]


def test_history_rejects_foreign_ids():
    with pytest.raises(ValueError):
        History().save(Chat(id="../../x", messages=[Message("user", "x")]))


@pytest.mark.parametrize(
    "code, words", [(400, "refused"), (403, "login"), (404, "/model"), (429, "limit"), (503, "503")]
)
def test_api_errors_are_explained_without_the_key(code, words):
    error = errors.APIError(code, {"error": {"message": "bad KEY123 thing", "status": "X"}})
    text = explain(error, "some-model", "KEY123")
    assert words in text and "KEY123" not in text


class Models:
    def __init__(self, error=None):
        self.error, self.request = error, None

    async def generate_content_stream(self, **request):
        self.request = request
        if self.error:
            raise self.error

        async def chunks():
            for text in ("a", None, "b"):
                yield SimpleNamespace(text=text)

        return chunks()


async def test_gemini_client_request_and_errors():
    ai = Gemini("fake")
    models = Models()
    ai._client = SimpleNamespace(aio=SimpleNamespace(models=models))
    pieces = [p async for p in ai.stream([Message("user", "hi")], "m")]
    assert pieces == ["a", "b"]
    assert models.request["model"] == "m"
    assert models.request["contents"][0].role == "user"
    assert models.request["contents"][0].parts[0].text == "hi"
    models.error = OSError("offline")
    with pytest.raises(AIError, match="internet"):
        [p async for p in ai.stream([Message("user", "hi")], "m")]


def test_one_voice_system():
    one = [SimpleNamespace(id="only", name="Only Voice")]
    two = [*one, SimpleNamespace(id="zira", name="Zira")]
    for platform in ("win32", "linux", "darwin"):
        assert choose_voice(one, "", platform) is None
        assert choose_voice([], "zira", platform) is None
        assert choose_voice(None, "", platform) is None
        assert choose_voice(two, "ZIRA", platform) == "zira"
    assert choose_voice(two, "", "win32") == "zira"


def test_split_wake():
    assert split_wake("Hey Jarvis what Time is it", "jarvis") == "what Time is it"
    assert split_wake("Jarvis", "jarvis") == ""
    assert split_wake("hello there", "jarvis") is None


def test_speakable():
    assert (
        speakable("# Hi\n- **a** [b](http://c)\n```\nx\n```") == "Hi\na b\n (code, see the screen)"
    )


def fake_worker(tmp_path, monkeypatch, code):
    path = tmp_path / "worker.py"
    path.write_text(code)
    monkeypatch.setattr("jarvis.voice._WORKER", path)
    monkeypatch.setattr(Voice, "speak_problem", lambda self: "")
    monkeypatch.setattr(Voice, "listen_problem", lambda self: "")
    return Voice(Settings())


async def test_voice_process_protocol(tmp_path, monkeypatch):
    voice = fake_worker(
        tmp_path, monkeypatch,
        'print("ALSA noise")\nprint(\'{"event":"listening"}\')\n'
        'print(\'{"event":"text","text":"hi"}\')',
    )  # fmt: skip
    events = []
    assert await voice.listen(False, events.append) == "hi"
    assert events == ["listening"]


async def test_voice_process_is_killed_on_stop(tmp_path, monkeypatch):
    voice = fake_worker(tmp_path, monkeypatch, "import time; time.sleep(60)")
    task = asyncio.create_task(voice.speak("x"))
    await asyncio.sleep(0.3)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(task, 3)


async def test_voice_process_crash_is_an_error(tmp_path, monkeypatch):
    voice = fake_worker(tmp_path, monkeypatch, "raise SystemExit(1)")
    with pytest.raises(VoiceError):
        await voice.listen(False, lambda event: None)


def test_worker_without_libraries_answers_cleanly(tmp_path):
    (tmp_path / "speech_recognition.py").write_text("raise ImportError('missing')")
    request = {
        "mode": "listen",
        "text": "",
        "voice": "",
        "rate": 1,
        "language": "",
        "wake_word": "",
    }
    from jarvis import voice

    done = subprocess.run(
        [sys.executable, "-P", str(voice._WORKER)],
        input=json.dumps(request) + "\n",
        capture_output=True, text=True, timeout=20,
        env={"PYTHONPATH": str(tmp_path)},
    )  # fmt: skip
    assert json.loads(done.stdout.splitlines()[-1])["event"] == "error"


async def test_real_sdk_against_a_local_server(monkeypatch):
    """The real google-genai client streams from a fake Gemini on this computer."""
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append((self.path, self.headers["x-goog-api-key"], body))
            if "bad-model" in self.path:
                reply = {"error": {"code": 404, "message": "no such model", "status": "NOT_FOUND"}}
                data, status = json.dumps(reply).encode(), 404
            else:
                parts = [
                    {"candidates": [{"content": {"role": "model", "parts": [{"text": text}]}}]}
                    for text in ("Hel", "lo")
                ]
                data = b"".join(b"data: " + json.dumps(p).encode() + b"\r\n\r\n" for p in parts)
                status = 200
            self.send_response(status)
            self.send_header("Content-Type", "text/event-stream" if status == 200 else "text/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", f"http://127.0.0.1:{server.server_port}")
    ai = Gemini("fake-key")
    chat = [Message("user", "a"), Message("model", "b"), Message("user", "c")]
    try:
        assert [p async for p in ai.stream(chat, "good-model")] == ["Hel", "lo"]
        path, key, body = requests[0]
        assert "good-model:streamGenerateContent" in path and key == "fake-key"
        assert [c["role"] for c in body["contents"]] == ["user", "model", "user"]
        assert "Jarvis" in body["systemInstruction"]["parts"][0]["text"]
        with pytest.raises(AIError, match="does not know the model bad-model"):
            [p async for p in ai.stream(chat, "bad-model")]
    finally:
        server.shutdown()
        server.server_close()
    with pytest.raises(AIError, match="Could not reach Gemini"):
        [p async for p in ai.stream(chat, "good-model")]
    await ai.close()


FAKE_SR = """
import os
class UnknownValueError(Exception): pass
heard = os.environ["HEARD"].split("|")
class Microphone:
    def __enter__(self): return self
    def __exit__(self, *args): pass
class Recognizer:
    def adjust_for_ambient_noise(self, source, duration): pass
    def listen(self, source, timeout=None, phrase_time_limit=None): return heard.pop(0)
    def recognize_google(self, audio, language):
        if audio == "?": raise UnknownValueError
        return audio
"""


@pytest.mark.parametrize(
    "mode, heard, result",
    [
        ("listen", "hello", "hello"),
        ("wake", "noise|?|Jarvis open google", "open google"),
        ("wake", "Jarvis|what time is it", "what time is it"),
    ],
)
def test_worker_listens(tmp_path, mode, heard, result):
    from jarvis import voice

    (tmp_path / "speech_recognition.py").write_text(FAKE_SR)
    (tmp_path / "pyttsx3.py").write_text("raise ImportError")
    request = {"mode": mode, "voice": "", "rate": 1, "language": "", "wake_word": "jarvis"}
    done = subprocess.run(
        [sys.executable, "-P", str(voice._WORKER)],
        input=json.dumps(request) + "\n",
        capture_output=True, text=True, timeout=20,
        env={"PYTHONPATH": str(tmp_path), "HEARD": heard},
    )  # fmt: skip
    assert json.loads(done.stdout.splitlines()[-1]) == {"event": "text", "text": result}
