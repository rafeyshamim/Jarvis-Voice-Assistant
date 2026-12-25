# Jarvis

Chat with Google Gemini in your terminal, by typing or by voice.

![Jarvis answering a question about Python lists and tuples](docs/screenshots/chat.png)

- Answers appear while they are written, with tables and code
- Your chats are saved on your computer and you can go back to them
- Say "Jarvis" and ask, or press one key and talk (optional)
- Answers can be read aloud (optional)
- "open google" opens the site in your browser

## Install

You need Python 3.11 or newer, and [uv](https://docs.astral.sh/uv/) or
[pipx](https://pipx.pypa.io/).

```sh
uv tool install git+https://github.com/rafeyshamim/Jarvis-Voice-Assistant
# or
pipx install git+https://github.com/rafeyshamim/Jarvis-Voice-Assistant
```

This installs text chat. For voice, see [Voice](#voice).

## Set up your key

1. Get a free Gemini API key at <https://aistudio.google.com/apikey>.
2. Save it (it stays hidden while you paste) and start Jarvis:

```sh
jarvis login
jarvis
```

The key is saved in `~/.config/jarvis/key` and only your user can read it. You
can also set the environment variable `GEMINI_API_KEY` or `GOOGLE_API_KEY`
instead. Never put your key in the code or in git.

## Keys

Press `F1` or `?` (when the message box is empty) to see all keys.

| While typing | | After `esc` | |
|---|---|---|---|
| `enter` | send | `i` | type again |
| `ctrl+j` | new line | `j` `k` `g` `G` | scroll |
| `esc` | stop, else leave the message box | `tab` `h` `l` | go to the chat list and back |
| `ctrl+n` | new chat | `enter` | open the selected chat |
| `ctrl+t` | talk | `n` `t` `s` `y` | new, talk, spoken replies, copy |
| `ctrl+s` | spoken replies on/off | `w` | wake word mode on/off |
| `ctrl+y` | copy the last answer | `x` | stop |
| `ctrl+q` | quit | `?` `q` | help, quit |

You can also type commands: `/open google`, `/model NAME`, `/retry`, `/clear`,
`/delete`, `/help` and [more](docs/wiki/Keys-and-commands.md).

## Voice

Voice needs a microphone and a few extra packages.

| System | First install |
|---|---|
| Arch, CachyOS | `sudo pacman -S --needed portaudio espeak-ng base-devel` |
| Ubuntu, Debian | `sudo apt install portaudio19-dev python3-dev build-essential espeak-ng` |
| macOS | `brew install portaudio` |
| Windows | nothing extra |

Then install Jarvis with voice:

```sh
uv tool install --force "jarvis-voice-assistant[voice] @ git+https://github.com/rafeyshamim/Jarvis-Voice-Assistant"
jarvis doctor     # shows what is still missing
jarvis --voice    # waits for "Jarvis", then listens and answers aloud
```

Inside Jarvis, `ctrl+t` listens to one message (it ends when you pause) and
`ctrl+s` turns spoken replies on or off.

**What was tested:** text chat is tested automatically on Ubuntu and was run on
Arch. The voice packages were installed on Arch, but talking and listening with
a real microphone and speaker was not tested yet. Windows and macOS are not
tested. Please [open an issue](https://github.com/rafeyshamim/Jarvis-Voice-Assistant/issues)
if something does not work.

## Privacy

- Your messages go to **Google Gemini**: the newest part of the open chat, up to
  40 messages. Other saved chats are not sent. On Google's free tier, Google may
  use what you send to improve its products, so do not send secrets.
- When you talk, the sound goes to **Google's speech recognition**. In wake word
  mode this happens with everything the microphone hears, also before you say
  "Jarvis". The mode is off until you start it.
- Chats are saved in `~/.local/share/jarvis/chats`, readable only by your user.
- Jarvis never runs commands from an answer, and it opens a page only when you
  ask for it.

## Problems

| Problem | What to do |
|---|---|
| "No API key" | Run `jarvis login` |
| "Gemini does not know the model" | Type `/model` and a name from [Google's list](https://ai.google.dev/gemini-api/docs/models) |
| "usage limit is reached" | Wait a little, then type `/retry` |
| Voice does not work | Run `jarvis doctor` |

More in [Troubleshooting](docs/wiki/Troubleshooting.md). All pages:
[docs/wiki](docs/wiki/Home.md).

## Run from source

```sh
git clone https://github.com/rafeyshamim/Jarvis-Voice-Assistant
cd Jarvis-Voice-Assistant
python -m venv .venv
.venv/bin/pip install -r requirements.txt    # Windows: .venv\Scripts\pip
.venv/bin/python main.py
```

`README.txt` is the note from the first version (2025). Its setup steps are out
of date; use this page.

## Credits

Made by Mohd Rafey Shamim Khan ([rafeyshamim](https://github.com/rafeyshamim)).
[MIT licence](LICENSE). Jarvis is not a Google product.
