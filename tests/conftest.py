"""Shared test setup: throwaway git projects and scripted (y/n) answers."""
import builtins
import subprocess
from types import SimpleNamespace

import pytest

from agent.loop import run_tool
from agent.tools import TOOLS


def sh(folder, *args):
    done = subprocess.run(
        ["git", "-C", str(folder), *args], check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


def write(repo, name, text):
    (repo / name).write_text(text)


def save(repo, name, text, message="change"):
    write(repo, name, text)
    sh(repo, "add", "--", name)
    sh(repo, "commit", "-qm", message)


def use(repo, tool, **args):
    return run_tool(TOOLS, repo, SimpleNamespace(name=tool, args=args))


@pytest.fixture(autouse=True)
def private_git(monkeypatch, tmp_path):
    """Keep your own git settings and projects out of the tests."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "test")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "test@example.com")


@pytest.fixture
def repo(tmp_path):
    folder = tmp_path / "project"
    sh(tmp_path, "init", "-qb", "main", str(folder))
    save(folder, "notes.txt", "first\n", "first")
    return folder


@pytest.fixture
def remote(tmp_path, repo):
    """A local folder standing in for GitHub."""
    folder = tmp_path / "remote.git"
    sh(tmp_path, "init", "-q", "--bare", "-b", "main", str(folder))
    sh(repo, "remote", "add", "origin", str(folder))
    sh(repo, "push", "-q", "-u", "origin", "main")
    return folder


@pytest.fixture
def answer(monkeypatch):
    """answer("y", "n") replies to the prompts in that order, then says no."""
    def script(*replies):
        waiting = list(replies)
        asked = []

        def fake_input(prompt=""):
            asked.append(prompt)
            return waiting.pop(0) if waiting else "n"

        monkeypatch.setattr(builtins, "input", fake_input)
        return asked

    return script
