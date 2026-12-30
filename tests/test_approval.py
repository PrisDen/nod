"""Nothing changes unless you type y."""
import pytest
from conftest import sh, use, write

from agent.safety import approve


@pytest.mark.parametrize("reply", ["n", "", "yes", "Y", "haan"])
def test_only_y_approves(answer, reply):
    answer(reply)
    assert approve("Go?") is False


def test_no_leaves_the_commit_undone(repo, answer):
    write(repo, "notes.txt", "second\n")
    answer("n")
    done = use(repo, "commit", files=["notes.txt"], message="Update notes")
    assert not done["ok"]
    assert sh(repo, "log", "--format=%s") == "first"


def test_yes_commits(repo, answer):
    write(repo, "notes.txt", "second\n")
    answer("y")
    assert use(repo, "commit", files=["notes.txt"], message="Update notes")["ok"]
    assert sh(repo, "log", "-1", "--format=%s") == "Update notes"


def test_commit_works_after_git_mv(repo, answer):
    sh(repo, "mv", "notes.txt", "todo.txt")
    answer("y")
    done = use(repo, "commit", files=["notes.txt", "todo.txt"], message="Rename")
    assert done["ok"]
    assert sh(repo, "status", "--porcelain") == ""


@pytest.mark.parametrize("name", ["-d", "has space", "a..b"])
def test_bad_branch_names_are_refused(repo, answer, name):
    answer("y")
    assert not use(repo, "create_branch", name=name)["ok"]
    assert sh(repo, "branch", "--show-current") == "main"


@pytest.mark.parametrize("url", [
    "ext::sh -c id",
    "https://token@github.com/a/b",
    "https://example.com/a/b",
])
def test_only_github_links_are_accepted(repo, answer, url):
    answer("y")
    assert not use(repo, "connect", url=url)["ok"]
    assert sh(repo, "remote") == ""
