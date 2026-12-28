"""Starts nod and runs the chat."""
from pathlib import Path

from agent.llm import Model

KEY_FILE = Path.home() / ".config" / "github-agent" / "env"


def load_key():
    if not KEY_FILE.exists():
        raise SystemExit(f"No key file found at {KEY_FILE}")
    for line in KEY_FILE.read_text(encoding="utf-8").splitlines():
        name, _, value = line.partition("=")
        if name.strip() == "GEMINI_API_KEY" and value.strip():
            return value.strip()
    raise SystemExit(f"GEMINI_API_KEY is missing or empty in {KEY_FILE}")


def main():
    model = Model(load_key())
    print("nod is ready. Type 'exit' to quit.")

    while True:
        try:
            message = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):  # Ctrl+D or Ctrl+C
            print()
            break

        if message.lower() == "exit":
            break
        if not message:
            continue

        try:
            print(f"\nNod: {model.send(message)}")
        except Exception as error:  # show the problem and keep running
            print(f"\nSomething went wrong: {error}")


if __name__ == "__main__":
    main()
