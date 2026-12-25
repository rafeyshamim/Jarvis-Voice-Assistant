# Troubleshooting

Start with `jarvis doctor`.

| Problem | What to do |
|---|---|
| `jarvis: command not found` | Run `uv tool update-shell` or `pipx ensurepath`, then open a new terminal |
| "No API key" | Run `jarvis login` |
| "Gemini did not accept the API key" | Make a new key at <https://aistudio.google.com/apikey> and run `jarvis login`. Check that no old `GEMINI_API_KEY` is set |
| "Gemini does not know the model" | Models get retired. Type `/model` and a name from [Google's list](https://ai.google.dev/gemini-api/docs/models) |
| "The Gemini usage limit is reached" | Wait, then type `/retry` |
| "Could not reach Gemini" | Check your internet, then type `/retry` |
| "Voice is not installed" | See [Voice](Voice.md) |
| Installing voice fails with `portaudio.h` not found | Install the system packages from [Voice](Voice.md) first |
| "Spoken replies need the system package espeak-ng" | Install `espeak-ng` |
| "The microphone could not be used" | Check that a microphone is connected and allowed in your system settings |
| "I could not understand that" | Speak closer, and check `language` in [Configuration](Configuration.md) |
| "saved chat(s) could not be read" | The file is damaged. It stays in `~/.local/share/jarvis/chats`; repair or delete it |
| Copy does nothing | Install `wl-clipboard` (Wayland) or `xclip` (X11) |
| No chat list | The window is narrower than 70 columns. Make it wider |

Still stuck? [Open an issue](https://github.com/rafeyshamim/Jarvis-Voice-Assistant/issues)
with the output of `jarvis doctor`. It never shows your key.
