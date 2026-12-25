# Keys and commands

![The help popup with all keys](https://github.com/rafeyshamim/Jarvis-Voice-Assistant/raw/main/docs/screenshots/help.png)

## While typing

| Key | What it does |
|---|---|
| `enter` | send |
| `ctrl+j` | new line |
| `esc` | stop the answer, the voice or the microphone; if nothing runs, leave the message box |
| `ctrl+n` | new chat |
| `ctrl+t` | talk: speak one message |
| `ctrl+s` | spoken replies on or off |
| `ctrl+y` | copy the last answer |
| `F1`, or `?` in an empty box | help |
| `ctrl+q` | quit |

## After `esc`

| Key | What it does |
|---|---|
| `i` or `/` | go back to the message box |
| `j` `k` `g` `G` | down, up, start, end |
| `tab`, `h`, `l` | go to the chat list and back |
| `enter` | open the selected chat |
| `n` `t` `s` `y` | new chat, talk, spoken replies, copy |
| `w` | wake word mode on or off |
| `x` | stop |
| `?` | help |
| `q` | quit |

## Commands in the message box

| Command | What it does |
|---|---|
| `/open google` | open a site in your browser |
| `/open example.com` | open an address (only http and https) |
| `/model` | show the model |
| `/model NAME` | change the model and remember it |
| `/retry` | ask the last question again |
| `/new` or `/clear` | start an empty chat; the old one stays saved |
| `/delete` | delete the open chat from disk, without asking again |
| `/talk` `/wake` `/speak` `/copy` `/stop` `/help` `/quit` | same as the keys |

Site names that work: google, youtube, github, gmail, wikipedia, maps, stack
overflow. The sentence "open google" works too, typed or spoken.

## In the shell

| Command | What it does |
|---|---|
| `jarvis` | start |
| `jarvis --voice` | start with wake word mode and spoken replies |
| `jarvis --model NAME` | use another model this time only |
| `jarvis login` / `jarvis logout` | save or delete the API key |
| `jarvis doctor` | check the setup |
