"""The terminal window."""

import asyncio
import re
from weakref import WeakSet

from rich.text import Text
from textual import events, on, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.css.query import NoMatches
from textual.message import Message as Event
from textual.screen import ModalScreen, Screen
from textual.theme import Theme
from textual.widgets import Markdown, OptionList, Static, TextArea
from textual.widgets.option_list import Option
from textual.worker import Worker, WorkerCancelled, WorkerFailed, get_current_worker

from jarvis import links
from jarvis.ai import AIError, Gemini
from jarvis.clipboard import copy_native
from jarvis.config import MODEL_NAME, clean, load_key, load_settings
from jarvis.history import Chat, History, Message
from jarvis.voice import Voice, VoiceError

RED = "#ff2d46"
MAX_SHOWN = 80  # older messages of a long chat stay saved but are not drawn
MAX_INPUT = 50_000

THEME = Theme(
    name="jarvis",
    primary=RED,
    secondary="#8a8a8a",
    accent=RED,
    warning="#e0a030",
    error=RED,
    success="#7fbf7f",
    foreground="#dddddd",
    background="#121212",
    surface="#121212",
    panel="#1c1c1c",
    dark=True,
)

HELP = [
    (
        "While typing",
        [
            ("enter", "send"),
            ("ctrl+j", "new line"),
            ("esc", "stop the answer or voice, else leave the message box"),
            ("ctrl+n", "new chat"),
            ("ctrl+t", "talk: speak one message (it ends when you pause)"),
            ("ctrl+s", "spoken replies on or off"),
            ("ctrl+y", "copy the last answer"),
            ("ctrl+q", "quit"),
        ],
    ),
    (
        "After esc",
        [
            ("i", "type again"),
            ("j k g G", "scroll the chat, or move in the list"),
            ("tab h l", "go to the chat list and back"),
            ("enter", "open the selected chat"),
            ("n t s y", "new, talk, spoken replies, copy"),
            ("w", "wake word mode on or off"),
            ("x", "stop"),
            ("?  q", "this help, quit"),
        ],
    ),
    (
        "Commands",
        [
            ("/open google", "open a site, or an address like example.com"),
            ("/model NAME", "show or change the Gemini model"),
            ("/retry", "ask the last question again"),
            ("/clear /new", "start an empty chat (the old one stays saved)"),
            ("/delete", "delete this chat from disk"),
            ("/talk /wake /speak /copy /stop /help /quit", ""),
        ],
    ),
]

WELCOME = """Hello, I am Jarvis. Type a question below and press enter.

Try “open google”, or press esc and then ? to see all keys."""

NO_KEY = """No Gemini API key was found, so I cannot answer yet.

1. Get a free key at https://aistudio.google.com/apikey
2. Quit (ctrl+q) and run:  jarvis login
3. Start jarvis again

“/open google” and your saved chats work without a key."""


class Prompt(TextArea):
    """The message box: enter sends, ctrl+j makes a new line."""

    class Submitted(Event):
        def __init__(self, text: str) -> None:
            super().__init__()
            self.text = text

    async def _on_key(self, event: events.Key) -> None:
        action = None
        if event.key == "enter":
            action = lambda: self.post_message(self.Submitted(self.text))  # noqa: E731
        elif event.key in ("ctrl+j", "shift+enter", "alt+enter"):
            action = lambda: self.insert("\n")  # noqa: E731
        elif event.key == "escape":
            action = self.app.action_escape
        elif event.key == "question_mark" and not self.text:
            action = self.app.action_help
        if action is None:
            await super()._on_key(event)
            return
        event.stop()
        event.prevent_default()
        action()


class ChatLog(VerticalScroll):
    BINDINGS = [
        Binding("j", "scroll_down", show=False),
        Binding("k", "scroll_up", show=False),
        Binding("g", "scroll_home", show=False),
        Binding("G", "scroll_end", show=False),
        Binding("h", "app.focus_chats", show=False),
    ]

    def compose(self) -> ComposeResult:
        # At least as high as the pane, so that a short chat starts at the top.
        yield Vertical(id="messages")


class ChatList(OptionList):
    BINDINGS = [
        Binding("j", "cursor_down", show=False),
        Binding("k", "cursor_up", show=False),
        Binding("g", "first", show=False),
        Binding("G", "last", show=False),
        Binding("l", "app.focus_log", show=False),
    ]


class Help(ModalScreen):
    BINDINGS = [
        Binding("escape,q,question_mark,f1,enter", "dismiss", show=False),
        Binding("j,down", "scroll(1)", show=False),
        Binding("k,up", "scroll(-1)", show=False),
    ]

    def compose(self) -> ComposeResult:
        text = Text()
        for number, (title, rows) in enumerate(HELP):
            text.append(("\n" if number else "") + title + "\n", style=f"bold {RED}")
            for keys, meaning in rows:
                text.append(f"  {keys:<13}" if meaning else f"  {keys}", style="bold")
                text.append(f" {meaning}\n" if meaning else "\n", style="#aaaaaa")
        text.rstrip()
        with VerticalScroll(id="help") as box:
            box.border_title = "Keys"
            box.border_subtitle = "j/k scroll · esc close"
            yield Static(text)

    def action_scroll(self, lines: int) -> None:
        self.query_one("#help").scroll_relative(y=lines, animate=False)


class JarvisApp(App):
    TITLE = "Jarvis"
    ENABLE_COMMAND_PALETTE = False
    HORIZONTAL_BREAKPOINTS = [(0, "-narrow"), (70, "-medium"), (110, "-wide")]
    CSS = """
    Screen { background: $background; color: $foreground; }
    * {
        scrollbar-size-vertical: 1;
        scrollbar-color: #444444; scrollbar-color-hover: #666666; scrollbar-color-active: $primary;
        scrollbar-background: $background; scrollbar-background-hover: $background;
        scrollbar-background-active: $background; scrollbar-corner-color: $background;
    }
    #side { width: 24; }
    .-wide #side { width: 32; }
    .-narrow #side { display: none; }
    #chats, #status, #log, #prompt {
        border: round #777777; border-title-color: #aaaaaa; background: $background;
        border-subtitle-color: #777777;
    }
    #chats:focus, #log:focus, #prompt:focus {
        border: round $primary; border-title-color: $primary; border-title-style: bold;
        border-subtitle-color: #999999; background-tint: transparent;
    }
    #chats { height: 1fr; padding: 0; text-wrap: nowrap; text-overflow: ellipsis; }
    #chats > .option-list--option-highlighted { background: #2a2a2a; color: $foreground; }
    #chats:focus > .option-list--option-highlighted { background: $primary; color: #ffffff; }
    #chats > .option-list--option-hover { background: #1f1f1f; }
    #status { height: 7; padding: 0 1; color: #aaaaaa; }
    #log { height: 1fr; padding: 0 1; }
    #messages { height: auto; min-height: 100%; }
    #prompt { height: auto; min-height: 3; max-height: 9; padding: 0; }
    #prompt .text-area--placeholder { color: #777777; }
    #keys { height: 1; padding: 0 1; color: #888888; text-wrap: nowrap; text-overflow: ellipsis; }
    .who { height: 1; color: #888888; margin-top: 1; }
    .who.model { color: $primary; text-style: bold; }
    .you { color: #ffffff; }
    .note { color: #aaaaaa; margin-top: 1; }
    .problem { color: $primary; margin-top: 1; }
    Markdown { padding: 0; margin: 0; background: $background; }
    Markdown > * { margin: 0 0 1 0; }
    Markdown > *:last-child { margin-bottom: 0; }
    MarkdownH1, MarkdownH2, MarkdownH3, MarkdownH4, MarkdownH5, MarkdownH6 {
        color: $primary; text-style: bold; content-align: left middle; background: $background;
    }
    Help { align: center middle; background: #000000 60%; }
    #help {
        width: 76; max-width: 96%; height: auto; max-height: 92%;
        border: round $primary; border-title-color: $primary; border-subtitle-color: #999999;
        background: $background; padding: 0 1;
    }
    Toast { background: #1c1c1c; }
    """
    BINDINGS = [
        Binding("ctrl+q", "quit", priority=True, show=False),
        Binding("ctrl+n", "new_chat", priority=True, show=False),
        Binding("ctrl+t", "talk", priority=True, show=False),
        Binding("ctrl+s", "toggle_speak", priority=True, show=False),
        Binding("ctrl+y", "copy_answer", priority=True, show=False),
        Binding("f1", "help", priority=True, show=False),
        Binding("question_mark", "help", show=False),
        Binding("i,slash", "focus_prompt", show=False),
        Binding("n", "new_chat", show=False),
        Binding("t", "talk", show=False),
        Binding("s", "toggle_speak", show=False),
        Binding("w", "toggle_wake", show=False),
        Binding("y", "copy_answer", show=False),
        Binding("x,escape", "stop", show=False),
        Binding("q", "quit", show=False),
    ]

    def __init__(
        self,
        ai=None,
        history: History | None = None,
        voice: Voice | None = None,
        model: str = "",
        wake: bool = False,
    ) -> None:
        super().__init__()
        self.settings, self._config_warning = load_settings()
        self.model = model or self.settings.model
        key = load_key()
        self.ai = ai or (Gemini(key) if key else None)
        self.history = history or History()
        self.voice = voice or Voice(self.settings)
        self.chat = Chat()
        self.chats: list[Chat] = []
        self.speak = self.settings.speak or wake
        self.wake = False
        self._start_wake = wake
        self.mic = "off"
        self.answering = self.speaking = False
        self._answer = self._speech = self._listener = None  # running workers
        self._begun: WeakSet[Worker] = WeakSet()

    # ---- layout ----

    @property
    def base(self) -> Screen:
        """The main screen, also while the help popup is on top of it."""
        return self.screen_stack[0]

    def compose(self) -> ComposeResult:
        with Horizontal():
            with Vertical(id="side"):
                chats = ChatList(id="chats", markup=False, compact=True)
                chats.border_title = "Chats"
                yield chats
                status = Static(id="status", markup=False)
                status.border_title = "Status"
                yield status
            with Vertical():
                yield ChatLog(id="log")
                prompt = Prompt(
                    id="prompt",
                    compact=True,
                    highlight_cursor_line=False,
                    placeholder="Ask anything, or: open google",
                )
                prompt.border_title = "Message"
                yield prompt
        yield Static(id="keys", markup=False)

    async def on_mount(self) -> None:
        self.register_theme(THEME)
        self.theme = "jarvis"
        self.base.query_one("#log").anchor()
        self.base.query_one(Prompt).focus()
        await self._show_chat()
        self._load_history()
        if self._config_warning:
            self._warn(self._config_warning)
        if self.speak and (problem := self.voice.speak_problem()):
            self.speak = False
            self._warn(problem)
            self._refresh_status()
        if self._start_wake:
            self.action_toggle_wake()

    async def on_unmount(self) -> None:
        if isinstance(self.ai, Gemini):
            await self.ai.close()

    @work
    async def _load_history(self) -> None:
        chats, broken = await asyncio.to_thread(self.history.load_all)
        known = {chat.id for chat in self.chats}
        self.chats += [chat for chat in chats if chat.id not in known]
        self._refresh_chats()
        if broken:
            self._warn(f"{len(broken)} saved chat(s) could not be read: {', '.join(broken[:3])}")

    def _refresh_chats(self) -> None:
        chats = self.base.query_one(ChatList)
        chats.clear_options()
        chats.add_options(Option(Text(c.title), id=c.id) for c in self.chats)
        for index, chat in enumerate(self.chats):
            if chat.id == self.chat.id:
                chats.highlighted = index
        chats.border_subtitle = str(len(self.chats)) if self.chats else ""

    def _refresh_status(self) -> None:
        if not self.is_running:
            return
        state = "answering…" if self.answering else "speaking…" if self.speaking else "ready"
        text = Text(no_wrap=True, overflow="ellipsis")
        listening = self.mic not in ("off",)
        rows = [
            ("state", state, state != "ready"),
            ("model", self.model.removeprefix("gemini-"), False),
            ("key", "ok" if self.ai else "missing", not self.ai),
            ("voice", "on" if self.speak else "off", self.speak),
            ("mic", self.mic, listening),
        ]
        for number, (name, value, strong) in enumerate(rows):
            text.append(("\n" if number else "") + f"{name:<6}")
            text.append(value, style=RED if strong else "#dddddd")
        try:
            self.base.query_one("#status", Static).update(text)
            prompt = self.base.query_one(Prompt)
            keys = self.base.query_one("#keys", Static)
        except NoMatches:
            return
        busy = self.answering or self.speaking or self.mic != "off"
        prompt.border_subtitle = {
            "off": "",
            "starting": "starting the microphone…",
            "listening": "listening, speak now…",
            "recognizing": "recognizing…",
        }.get(self.mic, f"say “{self.settings.wake_word}”")
        if prompt.has_focus:
            hint = "enter send · " + ("esc stop" if busy else "esc keys")
            hint += " · F1 help · ctrl+n new · ctrl+t talk · ctrl+s voice · ctrl+y copy"
        else:
            hint = "i type · " + ("x stop · " if busy else "") + "? help · q quit · n new"
            hint += " · tab chats · t talk · s voice · w wake · y copy"
        keys.update(hint)

    def on_descendant_focus(self) -> None:
        self._refresh_status()

    async def _show_chat(self) -> None:
        log = self.base.query_one(ChatLog)
        messages = log.query_one("#messages")
        await messages.remove_children()
        log.border_title = Text(self.chat.title if self.chat.messages else "New chat")
        shown = self.chat.messages[-MAX_SHOWN:]
        widgets = []
        if not self.ai:
            widgets.append(Static(NO_KEY, classes="problem", markup=False))
        elif not shown:
            widgets.append(Static(WELCOME, classes="note", markup=False))
        if len(shown) < len(self.chat.messages):
            hidden = len(self.chat.messages) - len(shown)
            widgets.append(Static(f"({hidden} older messages are not shown)", classes="note"))
        for message in shown:
            widgets += self._message_widgets(message)
        await messages.mount_all(widgets)
        log.anchor()
        self._refresh_status()

    def _message_widgets(self, message: Message) -> list:
        if message.role == "user":
            return [
                Static("You", classes="who"),
                Static(message.text, classes="you", markup=False),
            ]
        return [
            Static("Jarvis", classes="who model"),
            Markdown(message.text, open_links=False),
        ]

    async def _note(self, text: str, problem: bool = False) -> None:
        kind = "problem" if problem else "note"
        await self.base.query_one("#messages").mount(
            Static(clean(text), classes=kind, markup=False)
        )

    def _warn(self, text: str) -> None:
        self.notify(clean(text), severity="warning", markup=False, timeout=8)

    def _info(self, text: str) -> None:
        self.notify(clean(text), markup=False, timeout=3)

    @on(Markdown.LinkClicked)
    def _link_clicked(self, event: Markdown.LinkClicked) -> None:
        # Links in answers are untrusted: show the real address, the user decides.
        event.stop()
        self._info(f"To open this link type: /open {event.href}")

    # ---- sending and answering ----

    @on(Prompt.Submitted)
    async def _submitted(self, event: Prompt.Submitted) -> None:
        text = clean(event.text).strip()
        if not text:
            return
        if len(text) > MAX_INPUT:
            self._warn(f"This message is too long (limit {MAX_INPUT} characters).")
            return
        if await self.submit(text):
            self.base.query_one(Prompt).clear()

    async def submit(self, text: str) -> bool:
        """Handle one message or command. False means: keep it in the message box."""
        command = re.fullmatch(r"/([A-Za-z]+)(?:\s+(.*))?", text, re.DOTALL)
        if command:
            return await self._command(command[1].lower(), (command[2] or "").strip())
        if target := links.spoken_target(text):
            await self._open(target)
            return True
        if self.answering:
            self._warn("Jarvis is still answering. Press esc to stop it.")
            return False
        if not self.ai:
            self._warn("No API key. Quit and run: jarvis login")
            return False
        self._stop_speech()
        message = Message("user", text)
        self.chat.messages.append(message)
        if self.chat not in self.chats:
            self.chats.insert(0, self.chat)
            await self._show_chat()
        else:
            await self.base.query_one("#messages").mount_all(self._message_widgets(message))
        self._refresh_chats()
        self._save(self.chat)
        self._start_answer()
        return True

    def _start_answer(self) -> None:
        self.answering = True
        self.base.query_one(ChatLog).anchor()
        self._refresh_status()
        self._answer = self._run_answer(self.chat)

    @work(exit_on_error=False)
    async def _run_answer(self, chat: Chat) -> None:
        self._begun.add(get_current_worker())
        log = self.base.query_one("#messages")
        answer, problem, body, stream = "", "", None, None
        waiting = Static("Jarvis is thinking…", classes="note")
        await log.mount(waiting)
        source = self.ai.stream(chat.context(self.settings.max_messages), self.model)
        try:
            async for piece in source:
                piece = clean(piece)
                if not piece:
                    continue
                if body is None:
                    await waiting.remove()
                    title = Static("Jarvis", classes="who model")
                    body = Markdown(open_links=False)
                    await log.mount_all([title, body])
                    stream = Markdown.get_stream(body)
                answer += piece
                await stream.write(piece)
            if not answer.strip():
                problem = "Gemini sent an empty answer (it may have been blocked). Try /retry."
        except AIError as error:
            problem = str(error)
        except asyncio.CancelledError:
            problem = "Stopped."
            raise
        except Exception as error:  # a bug here must not close the window
            problem = f"Something went wrong: {type(error).__name__}"
        finally:
            if answer.strip():
                chat.messages.append(Message("model", answer))
                self._save(chat)
            self.answering = False
            try:
                if self.is_running:
                    await self._finish_answer(chat, waiting, stream, source, problem)
                    if answer and not problem and self.speak:
                        self._speech = self._run_speech(answer)
            finally:
                self._answer = None

    async def _finish_answer(self, chat, waiting, stream, source, problem: str) -> None:
        if hasattr(source, "aclose"):
            await source.aclose()
        if stream is not None:
            await stream.stop()
        if waiting.is_attached:
            await waiting.remove()
        if problem and chat is self.chat:
            await self._note(problem, problem=problem != "Stopped.")
        self._refresh_status()

    async def _stop_answer(self) -> None:
        """Stop the answer and wait until what was received is saved."""
        if worker := self._answer:
            worker.cancel()
            try:
                await worker.wait()
            except (WorkerCancelled, WorkerFailed):
                pass
            self.answering, self._answer = False, None

    def _save(self, chat: Chat) -> None:
        try:
            self.history.save(chat)
        except OSError as error:
            self._warn(f"This chat could not be saved: {error.strerror or error}")

    # ---- commands ----

    async def _command(self, name: str, argument: str) -> bool:
        actions = {
            "help": self.action_help,
            "copy": self.action_copy_answer,
            "speak": self.action_toggle_speak,
            "talk": self.action_talk,
            "wake": self.action_toggle_wake,
            "stop": self.action_stop,
            "quit": self.exit,
            "exit": self.exit,
        }
        if name in actions:
            actions[name]()
        elif name in ("new", "clear"):
            await self.action_new_chat()
        elif name == "open":
            if not argument:
                self._warn("Which site? For example: /open google")
                return False
            await self._open(argument)
        elif name == "model":
            return self._set_model(argument)
        elif name == "retry":
            await self._retry()
        elif name == "delete":
            await self._delete_chat()
        else:
            self._warn(f"Unknown command /{name}. Type /help to see all.")
            return False
        return True

    def _set_model(self, name: str) -> bool:
        if not name:
            self._info(f"Model: {self.model}. Change it with /model NAME")
            return True
        if not MODEL_NAME.fullmatch(name):
            self._warn("That is not a valid model name.")
            return False
        self.model = self.settings.model = name
        self._save_settings()
        self._info(f"Model is now {name}")
        self._refresh_status()
        return True

    def _save_settings(self) -> None:
        try:
            self.settings.save()
        except OSError as error:
            self._warn(f"Settings could not be saved: {error.strerror or error}")

    async def _open(self, target: str) -> None:
        try:
            url = links.resolve(target)
        except ValueError as error:
            await self._note(str(error), problem=True)
            return
        try:
            opened = await asyncio.to_thread(links.open_url, url)
        except Exception:
            opened = False
        if opened:
            await self._note(f"Opening {url}")
        else:
            await self._note(f"No browser could be started. The address is {url}", problem=True)

    async def _retry(self) -> None:
        if self.answering:
            self._warn("Jarvis is still answering.")
            return
        if not self.ai or not any(m.role == "user" for m in self.chat.messages):
            self._warn("There is nothing to ask again." if self.ai else "No API key.")
            return
        self._stop_speech()
        while self.chat.messages[-1].role != "user":
            self.chat.messages.pop()
        await self._show_chat()
        self._start_answer()

    async def _delete_chat(self) -> None:
        await self._stop_answer()
        if self.chat in self.chats:
            try:
                self.history.delete(self.chat)
            except OSError as error:
                self._warn(f"This chat could not be deleted: {error.strerror or error}")
                return
            self.chats.remove(self.chat)
            self._info("Chat deleted")
        await self._switch(Chat())

    async def _switch(self, chat: Chat) -> None:
        await self._stop_answer()
        self._stop_speech()
        self.chat = chat
        await self._show_chat()
        self._refresh_chats()
        self.base.query_one(Prompt).focus()

    @on(OptionList.OptionSelected, "#chats")
    async def _chat_selected(self, event: OptionList.OptionSelected) -> None:
        for chat in self.chats:
            if chat.id == event.option_id:
                await self._switch(chat)
                return

    # ---- voice ----

    @work(exit_on_error=False)
    async def _run_speech(self, text: str) -> None:
        self._begun.add(get_current_worker())
        self.speaking = True
        self._refresh_status()
        try:
            await self.voice.speak(text)
        except (VoiceError, OSError) as error:
            self._warn(str(error))
        finally:
            self.speaking = False
            self._speech = None
            self._refresh_status()

    def _stop_speech(self) -> None:
        self._cancel(self._speech)

    @work(exit_on_error=False)
    async def _run_listener(self, wake: bool) -> None:
        """Listen once, or again and again in wake word mode."""
        self._begun.add(get_current_worker())
        failures = 0
        try:
            while True:
                self._set_mic("starting")
                try:
                    text = await self.voice.listen(wake, self._mic_event)
                    failures = 0
                except (VoiceError, OSError) as error:
                    text = ""
                    failures += 1
                    self._warn(str(error))
                self._set_mic("off")
                if text and not isinstance(self.screen, Help):
                    await self.submit(text)
                if not wake:
                    return
                if failures >= 3:
                    self._warn("Wake word mode is off after 3 problems in a row.")
                    return
                # Do not listen to Jarvis's own voice.
                while self._answer or self._speech:
                    await asyncio.sleep(0.05)
                if failures:
                    await asyncio.sleep(1)
        finally:
            self.wake = False
            self._listener = None
            self._set_mic("off")

    def _mic_event(self, event: str) -> None:
        if event != "silent":
            self._set_mic({"waiting": f"“{self.settings.wake_word}”?"}.get(event, event))

    def _set_mic(self, state: str) -> None:
        self.mic = state
        self._refresh_status()

    def _cancel(self, worker: Worker | None) -> bool:
        if worker is None:
            return False
        worker.cancel()
        if (
            worker not in self._begun
        ):  # cancelled before its first step: its own cleanup will never run
            if worker is self._answer:
                self.answering, self._answer = False, None
            elif worker is self._speech:
                self.speaking, self._speech = False, None
            elif worker is self._listener:
                self.wake, self._listener, self.mic = False, None, "off"
            self._refresh_status()
        return True

    # ---- keys ----

    def check_action(self, action: str, parameters: tuple) -> bool | None:
        # While the help is open only its own keys and quit work.
        if isinstance(self.screen, ModalScreen) and action in {
            "new_chat", "talk", "toggle_speak", "toggle_wake", "copy_answer", "help",
            "focus_prompt", "stop",
        }:  # fmt: skip
            return False
        return True

    def action_help(self) -> None:
        self.push_screen(Help())

    def action_focus_prompt(self) -> None:
        self.base.query_one(Prompt).focus()

    def action_focus_chats(self) -> None:
        if self.base.query_one("#side").display:
            self.base.query_one(ChatList).focus()

    def action_focus_log(self) -> None:
        self.base.query_one(ChatLog).focus()

    async def action_new_chat(self) -> None:
        await self._switch(Chat())

    def action_escape(self) -> None:
        """Esc in the message box: stop what is running, else switch to single keys."""
        if not self.action_stop():
            self.base.query_one(ChatLog).focus()

    def action_stop(self) -> bool:
        return any(self._cancel(worker) for worker in (self._answer, self._speech, self._listener))

    def action_toggle_speak(self) -> None:
        if not self.speak and (problem := self.voice.speak_problem()):
            self._warn(problem)
            return
        self.speak = self.settings.speak = not self.speak
        if not self.speak:
            self._stop_speech()
        self._save_settings()
        self._refresh_status()

    def action_talk(self) -> None:
        if self._cancel(self._listener):
            return
        if problem := self.voice.listen_problem():
            self._warn(problem)
            return
        if self.answering:
            self._warn("Jarvis is still answering. Press esc to stop it.")
            return
        self._stop_speech()
        self._listener = self._run_listener(False)

    def action_toggle_wake(self) -> None:
        if self._cancel(self._listener):
            return
        if problem := self.voice.listen_problem():
            self._warn(problem)
            return
        self.wake = True
        self._listener = self._run_listener(True)

    def action_copy_answer(self) -> None:
        if not (answer := self.chat.last_answer):
            self._warn("There is no answer to copy yet.")
            return
        self.copy_to_clipboard(answer)  # works in most terminals, also over SSH
        copy_native(answer)
        self._info("Answer copied")
