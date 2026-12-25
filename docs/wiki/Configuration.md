# Configuration

Settings are in `~/.config/jarvis/config.json`. Jarvis creates the file when you
first change something, for example with `/model`. Close Jarvis before you edit
it.

```json
{
  "model": "gemini-3.8-flash",
  "speak": false,
  "voice": "",
  "rate": 180,
  "language": "en-US",
  "wake_word": "jarvis",
  "max_messages": 40
}
```

| Setting | Meaning |
|---|---|
| `model` | Gemini model. Names: [Google's list](https://ai.google.dev/gemini-api/docs/models) |
| `speak` | read answers aloud |
| `voice` | part of the name of a system voice, for example `"Zira"`. Empty means automatic |
| `rate` | speaking speed in words per minute, 50 to 500 |
| `language` | the language you speak, for example `"en-IN"` or `"hi-IN"` |
| `wake_word` | the word that starts voice mode |
| `max_messages` | how many messages of the open chat are sent to Gemini |

A broken file or a wrong value is ignored and Jarvis tells you about it.

## Files

| What | Where |
|---|---|
| API key | `~/.config/jarvis/key` |
| Settings | `~/.config/jarvis/config.json` |
| Saved chats | `~/.local/share/jarvis/chats/` |

`XDG_CONFIG_HOME` and `XDG_DATA_HOME` are respected. The same folders inside
your home folder are used on Windows and macOS.

## API key from the environment

`GEMINI_API_KEY` is used first, then `GOOGLE_API_KEY`, then the saved key.
