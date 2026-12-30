"""The nod command: a chat, or one fixed command that uses no AI."""
import sys
from pathlib import Path
from types import SimpleNamespace

from agent.action_tools import changed_files
from agent.loop import run_tool, run_turn
from agent.status_tools import git
from agent.tools import TOOLS

USAGE = """Usage:
  nod                    chat in this folder
  nod <folder>           chat in that folder
  nod status             branch and changed files
  nod check              password scan, lint and tests
  nod commit             commit all changed files, message written for you
  nod commit "message"   the same, with your own message
  nod branch <name>      create a branch and switch to it
  nod connect <link>     connect this folder to a GitHub repository
  nod pull               get new commits from GitHub
  nod push               run the checks, then push"""

# command: (tool it runs, name of the value typed after it)
COMMANDS = {
    "status": ("git_status", None),
    "check": ("run_checks", None),
    "commit": ("commit", "message"),
    "branch": ("create_branch", "name"),
    "connect": ("connect", "url"),
    "pull": ("pull", None),
    "push": ("push", None),
}


def find_project(path):
    top = git(path, "rev-parse", "--show-toplevel")
    if not top["ok"]:
        raise SystemExit(f"Not a git project: {path.resolve()}")
    return Path(top["output"])


def run_command(command, values):
    tool, value_name = COMMANDS[command]
    needed = 1 if value_name else 0
    if len(values) != needed and not (command == "commit" and not values):
        raise SystemExit(USAGE)
    repo = find_project(Path("."))
    args = {value_name: values[0]} if values else {}
    if command == "commit" and values:
        args["exact"] = True  # use your words as they are
    if command == "commit":
        args["files"] = sorted(changed_files(repo))
        if not args["files"]:
            raise SystemExit("Nothing to commit.")

    done = run_tool(TOOLS, repo, SimpleNamespace(name=tool, args=args))

    if done["output"].startswith("Declined"):
        print("Cancelled.")
    elif not TOOLS[tool]["question"] and not (command == "check" and done["ok"]):
        print(done["output"])  # other tools have already printed their outcome
    if not done["ok"]:
        raise SystemExit(1)


def chat(path):
    from agent.llm import create_model

    repo = find_project(path)
    try:
        model = create_model(TOOLS)
    except ValueError as error:  # missing key or a wrong setting
        raise SystemExit(str(error)) from error
    print(f"nod is ready in {repo}, using {model.name}. Type 'exit' to quit.")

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
        except Exception as error:  # noqa: BLE001 - forget the half-finished turn, keep running
            model.restore(history)
            print(f"\nSomething went wrong: {error}")


def main():
    words = sys.argv[1:]
    if not words:
        chat(Path("."))
    elif words[0] in COMMANDS:
        run_command(words[0], words[1:])
    elif len(words) == 1 and Path(words[0]).expanduser().is_dir():
        chat(Path(words[0]).expanduser())
    else:
        raise SystemExit(USAGE)


if __name__ == "__main__":
    main()