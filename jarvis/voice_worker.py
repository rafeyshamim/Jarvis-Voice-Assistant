"""Helper process for audio. Reads one JSON request, prints one JSON event per line.

It must not import anything from the jarvis package (see voice.py).
"""

import json
import sys


def emit(event: str, text: str = "") -> None:
    print(json.dumps({"event": event, "text": text}), flush=True)


def choose_voice(voices, wanted: str, platform: str = sys.platform) -> str | None:
    """Pick a voice id, or None to keep the system default.

    Windows usually has two voices and Jarvis likes the second; other systems
    may have one voice, none, or a hundred languages, so nothing is assumed.
    """
    voices = list(voices or [])
    if wanted:
        for voice in voices:
            if wanted.lower() in f"{voice.name} {voice.id}".lower():
                return voice.id
    if platform == "win32" and len(voices) > 1:
        return voices[1].id
    return None


def split_wake(heard: str, wake_word: str) -> str | None:
    """The words after the wake word ('' if none), or None if it was not said."""
    before, found, after = f" {heard.lower()} ".partition(f" {wake_word} ")
    if not found:
        return None
    return heard[len(before) + len(wake_word) :].strip() if after.strip() else ""


def speak(request: dict) -> None:
    import pyttsx3

    engine = pyttsx3.init()
    voice = choose_voice(engine.getProperty("voices"), request["voice"])
    if voice:
        engine.setProperty("voice", voice)
    engine.setProperty("rate", request["rate"])
    engine.say(request["text"])
    engine.runAndWait()


def listen(request: dict, wake: bool) -> str:
    import speech_recognition as sr

    recognizer = sr.Recognizer()

    def recognize(audio) -> str:
        return recognizer.recognize_google(audio, language=request["language"])

    def wait_for_wake_word() -> str:
        with sr.Microphone() as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.4)
            while True:
                emit("waiting")
                try:
                    heard = recognize(recognizer.listen(source, phrase_time_limit=10))
                except sr.UnknownValueError:
                    continue
                command = split_wake(heard, request["wake_word"])
                if command is not None:
                    return command

    if wake:
        if command := wait_for_wake_word():
            return command
        try:
            speak({**request, "text": "Yes?"})  # the microphone is closed meanwhile
        except Exception:
            emit("silent")  # no speech engine; the screen shows the state anyway
    with sr.Microphone() as source:
        if not wake:
            recognizer.adjust_for_ambient_noise(source, duration=0.4)
        emit("listening")
        audio = recognizer.listen(source, timeout=8, phrase_time_limit=30)
    emit("recognizing")
    return recognize(audio)


def main() -> None:
    request = json.loads(sys.stdin.readline())
    mode = request["mode"]
    try:
        if mode == "speak":
            speak(request)
            emit("done")
        else:
            emit("text", listen(request, wake=mode == "wake"))
    except Exception as error:
        name = type(error).__name__
        if name == "WaitTimeoutError":
            emit("error", "I did not hear anything.")
        elif name == "UnknownValueError":
            emit("error", "I could not understand that.")
        elif name == "RequestError":
            emit("error", "Speech recognition could not be reached. Check your internet.")
        elif mode == "speak":
            emit("error", f"Speaking failed: {name}: {error}")
        else:
            emit("error", f"The microphone could not be used: {name}: {error}")


if __name__ == "__main__":
    main()
