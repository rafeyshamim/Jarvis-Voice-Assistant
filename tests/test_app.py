import asyncio

import pytest
from conftest import FakeAI, FakeVoice
from textual.widgets import Markdown, Static

from jarvis.ai import AIError
from jarvis.app import Help, Prompt
from jarvis.history import Chat, History, Message
from jarvis.voice import VoiceError


async def until(pilot, condition, seconds=5):
    for _ in range(int(seconds / 0.02)):
        if condition():
            await pilot.pause()
            return
        await asyncio.sleep(0.02)
    raise AssertionError("timed out")


async def send(pilot, text):
    pilot.app.query_one(Prompt).focus()
    pilot.app.query_one(Prompt).load_text(text)
    await pilot.press("enter")
    await pilot.pause()


def screen_text(app):
    log = app.query_one("#log")
    texts = [str(w.render()) for w in log.query(Static)]
    return "\n".join(texts + [w.source for w in log.query(Markdown)])


def toasts(app):
    return " ".join(n.message for n in app._notifications)


async def test_starts_without_key_and_explains(make_app):
    app = make_app()
    async with app.run_test(size=(80, 24)) as pilot:
        assert "jarvis login" in screen_text(app)
        assert app.query_one("#log").scroll_y == 0  # short text starts at the top
        await send(pilot, "hello")
        assert app.query_one(Prompt).text == "hello"  # the message is not lost
        assert app.chat.messages == []


async def test_send_streams_saves_and_reloads(make_app):
    ai = FakeAI("Hello ", "**world**")
    app = make_app(ai)
    async with app.run_test() as pilot:
        await pilot.press(*"hi", "enter")
        await until(pilot, lambda: not app.answering and app.chat.last_answer)
        assert app.query_one(Prompt).text == ""
        assert "Hello **world**" in screen_text(app)
        await send(pilot, "again")
        await until(pilot, lambda: len(app.chat.messages) == 4)
    assert ai.seen[1][0] == [("user", "hi"), ("model", "Hello **world**"), ("user", "again")]

    files = list(History().folder.iterdir())
    assert len(files) == 1
    assert files[0].stat().st_mode & 0o777 == 0o600

    app = make_app(FakeAI())
    async with app.run_test() as pilot:
        await until(pilot, lambda: app.chats)
        await pilot.press("escape", "tab", "tab")
        app.action_focus_chats()
        await pilot.press("g", "enter")
        await until(pilot, lambda: app.chat.messages)
        assert "Hello **world**" in screen_text(app)


async def test_stop_keeps_partial_answer(make_app):
    app = make_app(FakeAI("partial", hang=True))
    async with app.run_test() as pilot:
        await send(pilot, "long story")
        await until(pilot, lambda: "partial" in screen_text(app))
        await send(pilot, "second")  # refused while answering, not lost
        assert app.query_one(Prompt).text == "second"
        await pilot.press("escape")
        await until(pilot, lambda: not app.answering)
        assert "Stopped." in screen_text(app)
    chats, broken = History().load_all()
    assert chats[0].last_answer == "partial" and not broken


async def test_switching_chat_stops_and_saves_the_right_chat(make_app):
    app = make_app(FakeAI("partial", hang=True))
    async with app.run_test() as pilot:
        await send(pilot, "first")
        await until(pilot, lambda: "partial" in screen_text(app))
        first = app.chat
        await pilot.press("ctrl+n")
        await until(pilot, lambda: app.chat is not first)
        assert first.last_answer == "partial"
        assert app.chat.messages == [] and "partial" not in screen_text(app)


@pytest.mark.parametrize("error", [AIError("limit [/red] reached"), RuntimeError("bug")])
async def test_error_is_shown_and_app_survives(make_app, error):
    ai = FakeAI(error=error)
    app = make_app(ai)
    async with app.run_test() as pilot:
        await send(pilot, "one")
        await until(pilot, lambda: not app.answering)
        assert ("limit [/red] reached" in screen_text(app)) or ("RuntimeError" in screen_text(app))
        ai.error, ai.pieces = None, ("fine",)
        await send(pilot, "/retry")
        await until(pilot, lambda: app.chat.last_answer == "fine")
        assert ai.seen[-1][0] == [("user", "one")]


async def test_quit_while_answering_saves(make_app):
    app = make_app(FakeAI("partial", hang=True))
    async with app.run_test() as pilot:
        await send(pilot, "q")
        await until(pilot, lambda: "partial" in screen_text(app))
        await pilot.press("ctrl+q")
    assert History().load_all()[0][0].last_answer == "partial"


async def test_markup_and_control_characters_are_harmless(make_app):
    app = make_app(FakeAI("[bold]x[/nope] \x1b[31mred\x07"))
    async with app.run_test() as pilot:
        await send(pilot, "[/] [red]title \x1b]0;evil\x07")
        await until(pilot, lambda: app.chat.last_answer)
        assert "[bold]x[/nope] [31mred" in screen_text(app)
        assert "[/] [red]title" in screen_text(app)
        assert "\x1b" not in screen_text(app)


async def test_corrupt_history_is_reported_not_fatal(make_app):
    history = History()
    history.save(Chat(messages=[Message("user", "good one")]))
    bad = history.folder / "20260101-000000-abcdef.json"
    for content in (b"{oops", b"\xff\xfe", b"[]", b'{"messages": [{"role": "x", "text": "y"}]}'):
        bad.write_bytes(content)
        app = make_app(FakeAI())
        async with app.run_test() as pilot:
            await until(pilot, lambda app=app: app.chats)
            assert [c.title for c in app.chats] == ["good one"]
            assert bad.name in toasts(app)
        assert bad.read_bytes() == content


async def test_help_popup(make_app):
    app = make_app(FakeAI())
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("question_mark")
        assert isinstance(app.screen, Help)
        await pilot.press("ctrl+n", "n")
        assert isinstance(app.screen, Help)
        await pilot.press("escape")
        assert not isinstance(app.screen, Help)
        await pilot.press(*"why?")
        assert app.query_one(Prompt).text == "why?"


async def test_open_command(make_app, opened):
    app = make_app(FakeAI())
    async with app.run_test() as pilot:
        for text in ("/open file:///etc/passwd", "/open javascript:alert(1)", "open file:///x"):
            await send(pilot, text)
        assert opened == []
        assert "Only http and https" in screen_text(app)
        await send(pilot, "open google")
        await send(pilot, "/open example.com")
        await until(pilot, lambda: len(opened) == 2)
    assert opened == ["https://www.google.com/", "https://example.com"]
    assert app.chat.messages == []


async def test_commands_and_newline(make_app):
    app = make_app(FakeAI("answer"))
    async with app.run_test() as pilot:
        await pilot.press("a", "ctrl+j", "b")
        assert app.query_one(Prompt).text == "a\nb"
        await pilot.press("enter")
        await until(pilot, lambda: app.chat.last_answer)
        copied = []
        app.copy_to_clipboard = copied.append
        await pilot.press("ctrl+y")
        assert copied == ["answer"]
        await send(pilot, "/model gemini-3.6-flash")
        assert app.model == "gemini-3.6-flash"
        await send(pilot, "/nonsense")
        assert "Unknown command" in toasts(app)
        await send(pilot, "/delete")
        assert app.chats == [] and list(History().folder.iterdir()) == []
    assert make_app().model == "gemini-3.6-flash"


async def test_voice_missing_is_explained(make_app):
    app = make_app(FakeAI())
    async with app.run_test() as pilot:
        await pilot.press("ctrl+t", "ctrl+s")
        assert "Voice is not installed" in toasts(app)
        assert not app.speak and app.mic == "off"


async def test_talk_sends_and_reply_is_spoken(make_app):
    voice = FakeVoice(["what is up"])
    app = make_app(FakeAI("not much"), voice)
    async with app.run_test() as pilot:
        await pilot.press("ctrl+s", "ctrl+t")
        await until(pilot, lambda: voice.spoken)
        assert app.chat.messages[0].text == "what is up"
    assert voice.spoken == ["not much"]


async def test_wake_mode_loops_and_stops(make_app):
    voice = FakeVoice(["first", VoiceError("noise"), "second"])
    app = make_app(FakeAI("ok"), voice, wake=True)
    async with app.run_test() as pilot:
        await until(pilot, lambda: len(app.chat.messages) == 4 and "?" in app.mic)
        await pilot.press("escape")
        await until(pilot, lambda: app.mic == "off")
        assert not app.wake


async def test_no_microphone_ends_wake_mode(make_app):
    app = make_app(FakeAI(), FakeVoice([VoiceError("no mic")] * 3), wake=True)
    async with app.run_test() as pilot:
        await until(pilot, lambda: "3 problems" in toasts(app), seconds=8)
        assert app.mic == "off" and app.is_running


@pytest.mark.parametrize("size", [(40, 12), (80, 24), (160, 45)])
async def test_layout_sizes(make_app, size):
    app = make_app(FakeAI())
    async with app.run_test(size=size):
        assert app.query_one("#side").display == (size[0] >= 70)
        assert app.query_one(Prompt).region.height >= 3
        assert app.query_one("#log").region.height > 3


async def test_answer_finishes_while_help_is_open(make_app):
    app = make_app(FakeAI("done", error=AIError("limit")))
    async with app.run_test() as pilot:
        await send(pilot, "x")
        await pilot.press("f1")
        await until(pilot, lambda: not app.answering and app.chat.last_answer)
        await pilot.press("escape")
        assert "done" in screen_text(app) and "limit" in screen_text(app)


async def test_stop_before_the_answer_starts(make_app):
    app = make_app(FakeAI("ok"))
    async with app.run_test() as pilot:
        await app.submit("x")
        app.action_stop()
        await until(pilot, lambda: not app.answering and app._answer is None)
        await app.submit("/retry")
        await until(pilot, lambda: app.chat.last_answer == "ok")
        await app.submit("y")
        await app.action_new_chat()
        assert not app.answering
