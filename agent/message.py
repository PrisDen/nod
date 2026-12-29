"""Writes a commit message from names and comments. The code itself is not sent."""
import ast
import io
import re
import tokenize

from agent.checks import is_env_file, run, secret_kinds
from agent.safety import approve

MAX_CHARS = 3000
MAX_ITEMS = 8  # names or comments listed per file
DEFS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def old_text(repo, name):
    """The file as it was in the last commit, or None if it is new."""
    done = run(repo, ["git", "show", f"HEAD:{name}"])
    return done.stdout if done.returncode == 0 else None


def new_text(repo, name):
    file = (repo / name).resolve()
    if not file.is_relative_to(repo.resolve()) or not file.is_file():
        return None
    return file.read_text(errors="replace")


def add_names(body, prefix, names):
    for node in body:
        if isinstance(node, ast.ClassDef):
            names[f"class {prefix}{node.name}"] = ""  # listed only if added or removed
            add_names(node.body, f"{prefix}{node.name}.", names)
        elif isinstance(node, DEFS):
            names[f"{prefix}{node.name}"] = ast.dump(node)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    names[prefix + target.id] = ast.dump(node)


def read_python(text):
    """Returns ({name: fingerprint}, [comments and docstrings])."""
    if text is None:
        return {}, []
    try:
        tree = ast.parse(text)
        comments = [token.string.lstrip("# ").strip()
                    for token in tokenize.generate_tokens(io.StringIO(text).readline)
                    if token.type == tokenize.COMMENT]
    except (SyntaxError, ValueError, tokenize.TokenError):
        return {}, []
    names = {}
    add_names(tree.body, "", names)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, *DEFS)) and ast.get_docstring(node):
            comments.append(ast.get_docstring(node).split("\n")[0])
    return names, comments


def describe(repo, name):
    old = old_text(repo, name)
    new = new_text(repo, name)
    status = "new file" if old is None else "deleted" if new is None else "changed"
    lines = [f"{name} ({status})"]
    if not name.endswith(".py") or is_env_file(name):
        return lines
    old_names, old_comments = read_python(old)
    new_names, new_comments = read_python(new)
    groups = {
        "added": [n for n in new_names if n not in old_names],
        "removed": [n for n in old_names if n not in new_names],
        "edited": [n for n in new_names if n in old_names and new_names[n] != old_names[n]],
        "comments": [c for c in new_comments if c not in old_comments],
    }
    for label, items in groups.items():
        if items:
            shown = ["[hidden]" if secret_kinds(item) else item[:120] for item in items]
            lines.append(f"  {label}: {'; '.join(shown[:MAX_ITEMS])}")
    return lines


def kind(name):
    """test, docs or chore when the file name alone makes it certain, else None."""
    base = name.rsplit("/", 1)[-1]
    folders = name.split("/")[:-1]
    if base.endswith(".py") and (base.startswith("test_") or base.endswith("_test.py")
                                 or base == "conftest.py" or "tests" in folders):
        return "test"
    if base.startswith(("README", "CHANGELOG", "LICENSE")) or "docs" in folders:
        return "docs"
    if base in ("pyproject.toml", "uv.lock", "requirements.txt", ".gitignore", ".python-version"):
        return "chore"
    return None


def add_prefix(message, files):
    """Adds "test: " and so on, only if every file is of that one kind."""
    kinds = {kind(name) for name in files}
    if len(kinds) != 1 or None in kinds or re.match(r"\w+(\([^)]*\))?!?:", message):
        return message
    return f"{kinds.pop()}: {message}"[:72]


def suggest(repo, files):
    """Shows what would be sent, and returns the message the model writes."""
    summary = "\n".join(line for name in files for line in describe(repo, name))[:MAX_CHARS]
    if not approve(f"\nThis will be sent to Gemini:\n\n{summary}\n\nSend it?"):
        raise ValueError('Nothing was sent. Write your own: nod commit "message"')
    from agent.cli import load_key  # imported here: cli imports the tools
    from agent.llm import write_message

    reply = write_message(load_key(), summary).strip().split("\n")[0]
    message = reply.strip(" \"'`")[:72]
    if not message:
        raise ValueError("Gemini returned an empty message.")
    return message