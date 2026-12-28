"""Starts nod and runs the chat."""
import sys
from pathlib import Path

from agent.action_tools import create_branch
from agent.llm import Model
from agent.loop import run_turn
from agent.status_tools import git, git_status

KEY_FILE = Path.home() / ".config" / "github-agent" / "env"

TOOLS = {
    "git_status": {
        "description": "Show the current branch and the changed files.",
        "parameters": {"type": "object", "properties": {}},
        "question": None,
        "run": git_status,
    },
    "create_branch": {
        "description": "Create a new git branch and switch to it.",
        "parameters": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "Branch name"}},
            "required": ["name"],
        },
        "question": lambda args: f'Create branch "{args.get("name")}"?',
        "run": create_branch,
    },
}


def load_key():
    if not KEY_FILE.exists():
        raise SystemExit(f"No key file found at {KEY_FILE}")
    for line in KEY_FILE.read_text(encoding="utf-8").splitlines():
        name, _, value = line.partition("=")
        if name.strip() == "GEMINI_API_KEY" and value.strip():
            return value.strip()
    raise SystemExit(f"GEMINI_API_KEY is missing or empty in {KEY_FILE}")


def find_project(path):
    top = git(path, "rev-parse", "--show-toplevel")
    if not top["ok"]:
        raise SystemExit(f"Not a git project: {path}")
    return Path(top["output"])


def main():
    repo = find_project(Path(sys.argv[1] if len(sys.argv) > 1 else ".").expanduser())
    model = Model(load_key(), TOOLS)
    print(f"nod is ready in {repo}. Type 'exit' to quit.")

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

        history = model.snapshot()
        try:
            print(f"\nNod: {run_turn(model, TOOLS, repo, message)}")
        except Exception as error:  # forget the half-finished turn, keep running
            model.restore(history)
            print(f"\nSomething went wrong: {error}")


if __name__ == "__main__":
    main()