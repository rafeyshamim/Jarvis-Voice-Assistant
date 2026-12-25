"""Talking to Google Gemini."""

import asyncio
import logging
from collections.abc import AsyncIterator

from jarvis.config import clean
from jarvis.history import Message

SYSTEM_PROMPT = (
    "You are Jarvis, a friendly and helpful assistant in the user's terminal. "
    "Answer clearly and briefly, and use Markdown when it helps. "
    "Your answers may be read aloud. You cannot run programs or open pages yourself."
)
TIMEOUT_MS = 120_000


class AIError(Exception):
    """A problem described in words the user can act on."""


def explain(error: Exception, model: str, key: str = "") -> str:
    code = getattr(error, "code", None)
    detail = clean(str(getattr(error, "message", None) or error or type(error).__name__))
    if key:
        detail = detail.replace(key, "***")
    detail = " ".join(detail.split())[:300]
    if code in (401, 403) or (code == 400 and "api key" in detail.lower()):
        return f"Gemini did not accept the API key. Run `jarvis login` to set a new one. ({detail})"
    if code == 404:
        return f"Gemini does not know the model {model}. Choose another with /model. ({detail})"
    if code == 429:
        return f"The Gemini usage limit is reached. Wait a little, then type /retry. ({detail})"
    if isinstance(code, int) and code >= 500:
        return f"Gemini has a problem right now ({code}). Try /retry in a moment."
    if isinstance(code, int):
        return f"Gemini refused the request ({code}): {detail}"
    module = type(error).__module__.split(".")[0]
    if isinstance(error, (OSError, TimeoutError)) or module.startswith(
        ("httpx", "httpcore", "aiohttp")  # newer SDKs use httpx2
    ):
        return "Could not reach Gemini. Check your internet connection, then type /retry."
    return f"Something went wrong: {type(error).__name__}: {detail}"


def _load_sdk():
    # Slow to import, so it is loaded in a thread and only when needed.
    from google import genai
    from google.genai import types

    logging.getLogger("google_genai").setLevel(logging.ERROR)
    return genai, types


class Gemini:
    def __init__(self, key: str) -> None:
        self._key = key
        self._client = None

    async def stream(self, messages: list[Message], model: str) -> AsyncIterator[str]:
        """Yield the answer piece by piece. Raises AIError."""
        try:
            genai, types = await asyncio.to_thread(_load_sdk)
            if self._client is None:
                self._client = genai.Client(
                    api_key=self._key,
                    vertexai=False,
                    http_options=types.HttpOptions(timeout=TIMEOUT_MS),
                )
            chunks = await self._client.aio.models.generate_content_stream(
                model=model,
                contents=[
                    types.Content(role=m.role, parts=[types.Part.from_text(text=m.text)])
                    for m in messages
                ],
                config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT),
            )
            async for chunk in chunks:
                if chunk.text:
                    yield chunk.text
        except Exception as error:
            raise AIError(explain(error, model, self._key)) from None

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aio.aclose()
            self._client.close()
            self._client = None
