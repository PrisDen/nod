"""Git helpers and tools that only look."""
import subprocess

from agent.safety import result


def git(repo, *args):
    done = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=False, capture_output=True, text=True, errors="replace", timeout=60,
    )
    output = (done.stdout + done.stderr).strip()
    return result(done.returncode == 0, output)


def git_status(repo):
    return git(repo, "status", "--short", "--branch", "--untracked-files=all")
