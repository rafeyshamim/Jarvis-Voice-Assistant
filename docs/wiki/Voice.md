# Voice

Voice is optional. Text chat works without a microphone and without these
packages.

## Install

1. System packages:

| System | Command |
|---|---|
| Arch, CachyOS | `sudo pacman -S --needed portaudio espeak-ng base-devel` |
| Ubuntu, Debian | `sudo apt install portaudio19-dev python3-dev build-essential espeak-ng` |
| macOS | `brew install portaudio` |
| Windows | nothing extra |

2. Jarvis with voice:

```sh
uv tool install --force "jarvis-voice-assistant[voice] @ git+https://github.com/rafeyshamim/Jarvis-Voice-Assistant"
```

3. Run `jarvis doctor`. It tells you what is still missing.

## Use

- **One message:** press `ctrl+t` and speak. It ends when you pause. The text is
  sent at once.
- **Wake word:** press `esc`, then `w`, or start with `jarvis --voice`. Say
  "Jarvis, what is the capital of Japan?", or only "Jarvis", then your question.
- **Spoken replies:** `ctrl+s`. Code is not read aloud.
- `esc` stops speaking and listening.

The language, voice, speed and wake word can be changed: see
[Configuration](Configuration.md).

## Tested?

The voice packages were installed on Arch Linux, and the program around them is
tested with a simulated microphone. A real microphone and speaker, Windows and
macOS were **not** tested yet.
