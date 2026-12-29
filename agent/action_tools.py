"""Tools that change something, and the question asked before each one."""
import os
import re
import subprocess

from agent.checks import check_all
from agent.message import add_prefix, suggest
from agent.safety import result
from agent.status_tools import git


def must(repo, *args):
    done = git(repo, *args)
    if not done["ok"]:
        raise ValueError(done["output"])
    return done["output"]


def hide_login(text):
    """Remove a username or token written inside a web address."""
    return re.sub(r"(https?://)[^/\s]+@", r"\1", text)


# Branch

def create_branch_question(repo, args):
    return f'Create branch "{args["name"]}"?'


def create_branch(repo, name):
    if name.startswith("-") or not git(repo, "check-ref-format", "--branch", name)["ok"]:
        return result(False, f'"{name}" is not a valid branch name.')
    done = git(repo, "switch", "-c", name)
    return result(done["ok"], done["output"])


# Commit

def changed_files(repo):
    # Read git directly: the output must not be trimmed or cut.
    # -z separates entries with a null character, so odd file names stay intact.
    output = subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain", "-z", "--untracked-files=all"],
        capture_output=True, text=True, errors="replace", check=True, timeout=60,
    ).stdout
    entries = iter(output.split("\0"))
    files = set()
    for entry in entries:
        if not entry:
            continue
        code, path = entry[:2], entry[3:]
        files.add(path)
        if "R" in code or "C" in code:  # a rename lists the old name next
            files.add(next(entries))
    return files


def check_files(repo, files):
    if not files:
        raise ValueError("No files were given.")
    unknown = [name for name in files if name not in changed_files(repo)]
    if unknown:
        raise ValueError(f"These are not changed files: {', '.join(unknown)}")


def commit_question(repo, args):
    check_files(repo, args["files"])
    exact = args.pop("exact", False)  # you typed the message yourself
    if not args.get("message"):
        args["message"] = suggest(repo, args["files"])
    if not exact:
        args["message"] = add_prefix(args["message"], args["files"])
    listed = "\n".join(f"  {name}" for name in args["files"])
    return f'\nFiles:\n{listed}\nMessage: {args["message"]}\nCommit?'


def commit(repo, files, message):
    check_files(repo, files)
    # Skip names already removed by git mv or git rm: "git add" fails on them.
    present = [name for name in files
               if os.path.lexists(repo / name)
               or must(repo, "--literal-pathspecs", "ls-files", "--", name)]
    if present:
        must(repo, "--literal-pathspecs", "add", "--", *present)
    done = git(repo, "--literal-pathspecs", "commit", "-m", message, "--", *files)
    return result(done["ok"], done["output"])


# Push

def current_branch(repo):
    return must(repo, "symbolic-ref", "--short", "HEAD")


def push_question(repo, args):
    branch = current_branch(repo)
    address = hide_login(must(repo, "remote", "get-url", "--push", "origin"))
    report = check_all(repo)
    if report["passwords_found"]:
        raise ValueError("Push blocked: a password or key was found. See the list on screen.")
    commits = must(repo, "log", "--oneline", "HEAD", "--not", "--remotes=origin")
    text = f"\nBranch: {branch}\nTo: {address}\nNew commits:\n{commits or '  none'}\n"
    if branch in ("main", "master", "develop"):
        text += f"Warning: you are pushing straight to {branch}.\n"
    if report["verdict"] != "READY":
        text += f"Warning: the checks say {report['verdict']}.\n"
    return text + "Push?"


def push(repo):
    done = git(repo, "push", "-u", "origin", current_branch(repo))
    return result(done["ok"], hide_login(done["output"]))