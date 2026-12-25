# Install

You need Python 3.11 or newer, and [uv](https://docs.astral.sh/uv/) or
[pipx](https://pipx.pypa.io/).

```sh
uv tool install git+https://github.com/rafeyshamim/Jarvis-Voice-Assistant
# or
pipx install git+https://github.com/rafeyshamim/Jarvis-Voice-Assistant
```

This installs text chat. For microphone and spoken replies see [Voice](Voice.md).

If the command `jarvis` is not found afterwards, run `uv tool update-shell` (or
`pipx ensurepath`) and open a new terminal.

## The API key

1. Get a free key at <https://aistudio.google.com/apikey>.
2. Run `jarvis login` and paste it. You will not see it while you paste.

`jarvis logout` deletes the saved key.

## Update

```sh
uv tool upgrade jarvis-voice-assistant
# or
pipx upgrade jarvis-voice-assistant
```

## Uninstall

```sh
uv tool uninstall jarvis-voice-assistant
```

Then delete `~/.config/jarvis` (key and settings) and `~/.local/share/jarvis`
(your saved chats), if you want them gone too.
