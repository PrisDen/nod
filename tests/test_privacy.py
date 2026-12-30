"""What may be sent to the model."""
from conftest import save, write

from agent.explain import project_files, snippet
from agent.message import add_prefix, describe

SECRET_LINE = "pass" + "word" + ' = "' + "not-a-real-one" + '"'


def test_commit_summary_has_names_but_no_code(repo):
    save(repo, "app.py", "def total():\n    return 1\n")
    write(repo, "app.py", "def total():\n    return 987654\n")
    summary = "\n".join(describe(repo, "app.py"))
    assert "total" in summary
    assert "987654" not in summary


def test_secret_looking_comment_is_hidden(repo):
    write(repo, "app.py", f"# {SECRET_LINE}\n")
    summary = "\n".join(describe(repo, "app.py"))
    assert "not-a-real-one" not in summary


def test_env_file_is_never_read(repo):
    write(repo, ".env", "KEY=value\n")
    assert snippet(repo, ".env", 1, project_files(repo)) == ""


def test_file_outside_the_project_is_never_read(tmp_path, repo):
    write(tmp_path, "outside.py", "x = 1\n")
    assert snippet(repo, "../outside.py", 1, {"../outside.py"}) == ""


def test_prefix_only_when_every_file_matches():
    assert add_prefix("Add case", ["tests/test_a.py"]) == "test: Add case"
    assert add_prefix("Add case", ["test_a.py", "app.py"]) == "Add case"
    assert add_prefix("Tune prompt", ["agent/prompt.md"]) == "Tune prompt"
