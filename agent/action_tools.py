"""Tools that change something, and the question asked before each one."""
import os
import re
import subprocess

from agent.checks import check_all
from agent.message import add_prefix, suggest
from agent.safety import approve, result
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

# Connect

GITHUB_LINK = re.compile(
    r"(https://github\.com/|git@github\.com:)[A-Za-z0-9-]+/[A-Za-z0-9._-]+?(\.git)?/?"
)


def connect_question(repo, args):
    url = args["url"].strip()
    if not GITHUB_LINK.fullmatch(url):
        raise ValueError("Use a GitHub link like https://github.com/name/project")
    if "origin" in must(repo, "remote").split():
        current = hide_login(must(repo, "remote", "get-url", "origin"))
        raise ValueError(f"This folder is already connected to {current}. Nothing was changed.")
    return f"\nConnect this folder to {url}?"


def connect(repo, url):
    done = git(repo, "remote", "add", "origin", url.strip())
    return result(done["ok"], done["output"] or f"Connected to {url.strip()}")

# Pull

def pull_question(repo, args):
    branch = current_branch(repo)
    if "origin" not in must(repo, "remote").split():
        raise ValueError("Not connected to GitHub yet. Use: nod connect <repository link>")
    if must(repo, "status", "--porcelain", "--untracked-files=no"):
        raise ValueError("You have uncommitted changes. Commit them first, then pull.")
    must(repo, "fetch", "origin")
    if not git(repo, "rev-parse", "--verify", "--quiet", f"origin/{branch}")["ok"]:
        raise ValueError(f'Nothing to pull: GitHub has no branch "{branch}" yet.')
    incoming = must(repo, "log", "--oneline", f"HEAD..origin/{branch}")
    if not incoming:
        raise ValueError("Nothing to pull. You already have everything from GitHub.")
    return (f"\nNew on GitHub ({branch}):\n{incoming}\n"
            "Pull, and put your own commits on top?")


def pull(repo):
    done = git(repo, "rebase", "--quiet", f"origin/{current_branch(repo)}")
    if done["ok"]:
        return result(True, "Pulled the new commits from GitHub.")
    clashes = git(repo, "diff", "--name-only", "--diff-filter=U")["output"]
    git(repo, "rebase", "--abort")  # put everything back as it was
    reason = f"These files clash:\n{clashes}" if clashes else done["output"]
    return result(False, f"Pull stopped, nothing was changed. {reason}")

# Push

def current_branch(repo):
    return must(repo, "symbolic-ref", "--short", "HEAD")

def pull_if_behind(repo, branch):
    """Pull first when GitHub is ahead, so the checks run on what will be pushed."""
    must(repo, "fetch", "origin")
    if not git(repo, "rev-parse", "--verify", "--quiet", f"origin/{branch}")["ok"]:
        return  # the branch is not on GitHub yet
    if not must(repo, "log", "--oneline", f"HEAD..origin/{branch}"):
        return
    if not approve(pull_question(repo, {})):
        raise ValueError("Push stopped: GitHub has commits that you have not pulled.")
    done = pull(repo)
    print(done["output"])
    if not done["ok"]:
        raise ValueError("Push stopped because the pull did not work.")

def push_question(repo, args):
    branch = current_branch(repo)
    if "origin" not in must(repo, "remote").split():
        raise ValueError("Not connected to GitHub yet. Use: nod connect <repository link>")
    pull_if_behind(repo, branch)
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