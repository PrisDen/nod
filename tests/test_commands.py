"""The fixed commands and the retry when the model is busy."""
import pytest
from google.genai import errors

from agent import llm
from agent.cli import COMMANDS, USAGE
from agent.tools import TOOLS


def test_every_command_in_the_help_exists():
    words = [line.split() for line in USAGE.splitlines()[1:]]
    listed = {w[1] for w in words if len(w) > 1 and w[1].isalpha() and w[1].islower()}
    listed -= {"chat"}
    assert listed <= set(COMMANDS)
    assert all(tool in TOOLS for tool, _ in COMMANDS.values())


def busy(code=503):
    return errors.APIError(code, {"error": {"message": "busy", "status": "UNAVAILABLE"}})


def fails(times, code=503):
    calls = []

    def request():
        calls.append(1)
        if len(calls) <= times:
            raise busy(code)
        return "done"

    return request, calls


def test_busy_model_is_asked_again(monkeypatch):
    monkeypatch.setattr(llm, "WAITS", (0, 0, 0))
    request, calls = fails(2)
    assert llm.with_retry(request, "Gemini", errors.APIError) == "done"
    assert len(calls) == 3


@pytest.mark.parametrize(("code", "tries"), [(503, 4), (400, 1)])
def test_gives_up(monkeypatch, code, tries):
    monkeypatch.setattr(llm, "WAITS", (0, 0, 0))
    request, calls = fails(10, code)
    with pytest.raises(errors.APIError):
        llm.with_retry(request, "Gemini", errors.APIError)
    assert len(calls) == tries
