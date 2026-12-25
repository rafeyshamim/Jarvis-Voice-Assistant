# Privacy and security

## What leaves your computer

- **Google Gemini** gets your message and the newest part of the open chat (up to
  40 messages and about 100,000 characters). Other saved chats are not sent.
- On the free tier of the Gemini API, Google may use your messages to improve its
  products ([pricing page](https://ai.google.dev/gemini-api/docs/pricing)). Do not send
  passwords or private data.
- **Google speech recognition** gets the sound when you use voice input. In wake
  word mode everything the microphone hears is sent there, also before you say
  "Jarvis". Voice input is off until you start it, and the status box shows it.
- Spoken replies are made on your computer.
- Jarvis has no statistics and contacts no other server.

## What is saved

Your chats, settings and API key are saved as plain files. On Linux and macOS
only your user can read them (mode 0600). They are not encrypted. `/delete`
removes the open chat, `jarvis logout` removes the key.

## How Jarvis protects you

- Answers are treated as untrusted text. They are shown but never run.
- Hidden control characters are removed, so an answer cannot control your
  terminal.
- A link in an answer is not opened when you click it. Jarvis shows the real
  address and you can open it with `/open`.
- Only http and https addresses are opened.
- The API key is typed hidden and is removed from error messages.
