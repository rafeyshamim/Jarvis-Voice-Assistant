"""Saved chats: one JSON file per chat, readable only by the owner."""

import json
import re
import secrets
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from jarvis.config import clean, data_dir, write_private

ROLES = ("user", "model")
MAX_LISTED = 300
_ID = re.compile(r"\d{8}-\d{6}-[0-9a-f]{6}")


@dataclass
class Message:
    role: str
    text: str


def _new_id() -> str:
    return f"{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(3)}"


@dataclass
class Chat:
    id: str = field(default_factory=_new_id)
    messages: list[Message] = field(default_factory=list)

    @property
    def title(self) -> str:
        for message in self.messages:
            if message.role == "user":
                return " ".join(message.text.split())[:60] or "New chat"
        return "New chat"

    @property
    def last_answer(self) -> str:
        return next((m.text for m in reversed(self.messages) if m.role == "model"), "")

    def context(self, max_messages: int, max_chars: int = 100_000) -> list[Message]:
        """The newest part of this chat to send: user first, turns alternating.

        Questions that never got an answer are left out, except the newest one.
        """
        turns = [
            message
            for message, following in zip(self.messages, [*self.messages[1:], None], strict=True)
            if message.role == "model" or following is None or following.role == "model"
        ]
        result: list[Message] = []
        used = 0
        for message in reversed(turns[-max_messages:]):
            used += len(message.text)
            if result and used > max_chars:
                break
            result.insert(0, message)
        while result and result[0].role != "user":
            result.pop(0)
        return result


class History:
    def __init__(self, folder: Path | None = None) -> None:
        self.folder = folder or data_dir() / "chats"

    def _path(self, chat_id: str) -> Path:
        if not _ID.fullmatch(chat_id):
            raise ValueError("bad chat id")
        return self.folder / f"{chat_id}.json"

    def save(self, chat: Chat) -> None:
        if not chat.messages:
            return
        data = {
            "id": chat.id,
            "title": chat.title,
            "messages": [{"role": m.role, "text": m.text} for m in chat.messages],
        }
        write_private(self._path(chat.id), json.dumps(data, ensure_ascii=False, indent=1))

    def delete(self, chat: Chat) -> None:
        self._path(chat.id).unlink(missing_ok=True)

    def load_all(self) -> tuple[list[Chat], list[str]]:
        """Return the chats, newest first, and the names of files that could not be read."""
        chats, broken = [], []
        try:
            paths = [p for p in self.folder.glob("*.json") if _ID.fullmatch(p.stem)]
        except OSError:
            return [], [str(self.folder)]
        for path in sorted(paths, key=lambda p: p.stem, reverse=True)[:MAX_LISTED]:
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                messages = [Message(m["role"], clean(m["text"])) for m in data["messages"]]
                if any(m.role not in ROLES for m in messages):
                    raise ValueError("unknown role")
            except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
                broken.append(path.name)  # left in place, so nothing is lost
                continue
            chats.append(Chat(path.stem, messages))
        return chats, broken
