# Development

```sh
git clone https://github.com/rafeyshamim/Jarvis-Voice-Assistant
cd Jarvis-Voice-Assistant
python -m venv .venv
.venv/bin/pip install -e . pytest pytest-asyncio ruff
.venv/bin/pytest
.venv/bin/ruff check . && .venv/bin/ruff format --check .
```

The tests need no API key, microphone or internet.

| File | Job |
|---|---|
| `jarvis/cli.py` | the `jarvis` command: login, logout, doctor |
| `jarvis/app.py` | the window ([Textual](https://textual.textualize.io/)) |
| `jarvis/ai.py` | Gemini requests and error messages |
| `jarvis/history.py` | saved chats |
| `jarvis/config.py` | settings, API key, file locations |
| `jarvis/links.py` | the "open" command |
| `jarvis/clipboard.py` | copying an answer |
| `jarvis/voice.py` | starts and stops the audio helper |
| `jarvis/voice_worker.py` | the audio helper: microphone and speech |

The audio helper is a separate process. Audio libraries can block, crash or print
messages; this way they cannot freeze or damage the window, and `esc` stops them
at once.

## This wiki

The pages live in `docs/wiki` in the repository. Change them there, then run
`docs/publish-wiki.sh`.
