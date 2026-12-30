"""Push and pull against a local stand-in for GitHub."""
from conftest import save, sh, use

# Built from pieces, so the password scan does not flag this test file itself.
FAKE_SECRET = "pass" + "word" + ' = "' + "not-a-real-one" + '"\n'


def other_person_pushes(tmp_path, remote, name, text):
    other = tmp_path / "other"
    sh(tmp_path, "clone", "-q", str(remote), str(other))
    save(other, name, text, "from GitHub")
    sh(other, "push", "-q")


def test_push_sends_the_commit(repo, remote, answer):
    save(repo, "notes.txt", "second\n", "second")
    answer("y")
    assert use(repo, "push")["ok"]
    assert sh(remote, "log", "-1", "--format=%s", "main") == "second"


def test_password_blocks_push_even_if_removed_later(repo, remote, answer):
    save(repo, "conf.txt", FAKE_SECRET, "add secret")
    save(repo, "conf.txt", "clean\n", "remove secret")
    answer("y")
    done = use(repo, "push")
    assert not done["ok"]
    assert "blocked" in done["output"]
    assert sh(remote, "log", "-1", "--format=%s", "main") == "first"


def test_push_pulls_first(tmp_path, repo, remote, answer):
    other_person_pushes(tmp_path, remote, "theirs.txt", "hi\n")
    save(repo, "mine.txt", "hello\n", "mine")
    asked = answer("y", "y")
    assert use(repo, "push")["ok"]
    assert "Pull" in asked[0]
    assert "Push?" in asked[1]
    assert sh(remote, "log", "--format=%s", "main").split("\n")[:2] == ["mine", "from GitHub"]


def test_clash_changes_nothing(tmp_path, repo, remote, answer):
    other_person_pushes(tmp_path, remote, "notes.txt", "theirs\n")
    save(repo, "notes.txt", "mine\n", "mine")
    before = sh(repo, "rev-parse", "HEAD")
    answer("y")
    done = use(repo, "pull")
    assert not done["ok"]
    assert "notes.txt" in done["output"]
    assert sh(repo, "rev-parse", "HEAD") == before
    assert sh(repo, "status", "--porcelain") == ""
