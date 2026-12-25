"""The `jarvis` command."""

import argparse
import getpass
import sys

from jarvis import __version__, config


def login() -> int:
    print("Get a free key at https://aistudio.google.com/apikey")
    try:
        config.save_key(getpass.getpass("Gemini API key (hidden while you paste): "))
    except (EOFError, KeyboardInterrupt):
        print("\nCancelled. Nothing was changed.")
        return 1
    except (ValueError, OSError) as error:
        print(f"Not saved: {error}", file=sys.stderr)
        return 1
    print(f"Saved in {config.key_path()} (only you can read it). Now run: jarvis")
    if config.key_source() != str(config.key_path()):
        print(f"Note: the {config.key_source()} is also set and is used first.")
    return 0


def logout() -> int:
    try:
        config.key_path().unlink()
    except FileNotFoundError:
        print("There is no saved key.")
        return 0
    except OSError as error:
        print(f"Could not delete the key: {error}", file=sys.stderr)
        return 1
    print("The saved key is deleted.")
    return 0


def doctor() -> int:
    from jarvis.voice import Voice

    settings, warning = config.load_settings()
    voice = Voice(settings)
    source = config.key_source()
    print(f"Jarvis        {__version__} (Python {sys.version.split()[0]})")
    print(f"API key       {'found: ' + source if source else 'missing. Run: jarvis login'}")
    print(f"Model         {settings.model}")
    print(f"Voice input   {voice.listen_problem() or 'installed (microphone not tested)'}")
    print(f"Spoken reply  {voice.speak_problem() or 'installed'}")
    print(f"Settings      {config.config_dir() / 'config.json'}")
    print(f"Saved chats   {config.data_dir() / 'chats'}")
    if warning:
        print(f"Warning       {warning}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="jarvis", description="Chat with Google Gemini in your terminal, by typing or voice."
    )
    parser.add_argument("--voice", action="store_true", help="start with wake word mode on")
    parser.add_argument("--model", help="use this Gemini model (this time only)")
    parser.add_argument("--version", action="version", version=f"jarvis {__version__}")
    parser.add_argument(
        "command",
        nargs="?",
        choices=["login", "logout", "doctor"],
        help="login: save your API key; logout: delete it; doctor: check the setup",
    )
    options = parser.parse_args(argv)
    if options.model and not config.MODEL_NAME.fullmatch(options.model):
        parser.error("that is not a valid model name")
    if options.command:
        return {"login": login, "logout": logout, "doctor": doctor}[options.command]()

    from jarvis.app import JarvisApp

    app = JarvisApp(model=options.model or "", wake=options.voice)
    app.run()
    return app.return_code or 0
