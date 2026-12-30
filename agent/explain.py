"""Prepares the few lines sent to the model, and shows them to you first."""
from pathlib import Path

from agent.checks import PROBLEMS, is_env_file, run, secret_kinds
from agent.llm import model_name
from agent.safety import result

AROUND = 5        # lines shown each side of the failing line
MAX_PROBLEMS = 3
MAX_CHARS = 4000
KEY_FILES = (".pem", ".key", ".p12", ".pfx")

approved = []     # holds exactly what you were shown


def hide(line):
    return "[hidden: possible password or key]" if secret_kinds(line) else line[:200]


def project_files(repo):
    listed = run(repo, ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"])
    return set(listed.stdout.split("\0"))


def snippet(repo, path, number, allowed):
    """Lines around the failure, or nothing if the file must not be read."""
    root = repo.resolve()
    file = (root / Path(path)).resolve()
    if not file.is_relative_to(root) or not file.is_file():
        return ""
    name = file.relative_to(root).as_posix()
    if name not in allowed or is_env_file(name) or name.endswith(KEY_FILES):
        return ""
    lines = file.read_text(errors="replace").split("\n")
    if any("PRIVATE KEY-----" in line for line in lines):
        return ""
    first = max(number - AROUND, 1)
    chosen = lines[first - 1:number + AROUND]
    body = "\n".join(f"{n:>4}{'>' if n == number else ' '} {hide(line)}"
                     for n, line in enumerate(chosen, first))
    return f"File: {name}\n{body}"


def build(repo):
    allowed = project_files(repo)
    parts = []
    for path, number, message in PROBLEMS[:MAX_PROBLEMS]:
        error = "\n".join(hide(line) for line in message.split("\n")[:5])
        parts.append(f"Error: {error}\n{snippet(repo, path, number, allowed)}".strip())
    return "\n\n".join(parts)[:MAX_CHARS]


def explain_question(repo, args):
    if not PROBLEMS:
        raise ValueError("No failure details yet. Run the checks first.")
    approved[:] = [build(repo)]
    return f"\nThis will be sent to {model_name()}:\n\n{approved[0]}\n\nSend it?"


def explain_failure(repo):
    return result(True, approved.pop())