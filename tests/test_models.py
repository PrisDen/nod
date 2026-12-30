"""Choosing a model, and what each one is sent. No real key or network is used."""
import json
from types import SimpleNamespace

import pytest

from agent import llm
from agent.tools import TOOLS


@pytest.fixture
def config(monkeypatch, tmp_path):
    def write(text):
        file = tmp_path / "env"
        file.write_text(text)
        monkeypatch.setattr(llm, "CONFIG_FILE", file)

    return write


@pytest.mark.parametrize(("text", "name", "model"), [
    ("GEMINI_API_KEY=k\n", "Gemini", "gemini-3.5-flash-lite"),
    ("ANTHROPIC_API_KEY=k\n", "Claude", "claude-haiku-5-5"),
    ("MODEL_PROVIDER=gpt\nGEMINI_API_KEY=a\nOPENAI_API_KEY=k\n", "OpenAI", "gpt-6-luna"),
    ("GEMINI_API_KEY=k\nGEMINI_MODEL=other\n", "Gemini", "other"),
])
def test_config_picks_the_model(config, text, name, model):
    config(text)
    provider, _, chosen_model = llm.chosen()
    assert (provider.name, chosen_model) == (name, model)


@pytest.mark.parametrize("text", [
    "MODEL_PROVIDER=claude\nGEMINI_API_KEY=k\n",
    "MODEL_PROVIDER=other\n",
    "GEMINI_API_KEY=\n",
])
def test_wrong_config_is_refused(config, text):
    config(text)
    with pytest.raises(ValueError, match="MODEL_PROVIDER|missing"):
        llm.chosen()


def test_claude_tool_round_trip():
    model = llm.Claude("placeholder", "claude-haiku-5-5", TOOLS)
    use = SimpleNamespace(type="tool_use", id="t1", name="git_status", input={})
    text = SimpleNamespace(type="text", text="clean")
    replies = [SimpleNamespace(stop_reason="tool_use", content=[use]),
               SimpleNamespace(stop_reason="end_turn", content=[text])]
    model.client = SimpleNamespace(
        messages=SimpleNamespace(create=lambda **_: replies.pop(0))
    )
    _, calls = model.send("status")
    assert calls[0].name == "git_status"
    answer, more = model.send_results([(calls[0], {"ok": True, "output": "x"})])
    assert (answer, more) == ("clean", [])
    assert model.history[2]["content"][0]["tool_use_id"] == "t1"


def test_openai_tool_round_trip():
    model = llm.OpenAI("placeholder", "gpt-6-luna", TOOLS)
    call = SimpleNamespace(
        type="function_call", call_id="c1", name="create_branch",
        arguments=json.dumps({"name": "fix"}), model_dump=lambda **_: {"id": "fc1"},
    )
    replies = [SimpleNamespace(status="completed", output=[call], output_text=""),
               SimpleNamespace(status="completed", output=[], output_text="done")]
    model.client = SimpleNamespace(
        responses=SimpleNamespace(create=lambda **_: replies.pop(0))
    )
    _, calls = model.send("new branch fix")
    assert calls[0].args == {"name": "fix"}
    answer, _ = model.send_results([(calls[0], {"ok": True, "output": "x"})])
    assert answer == "done"
    assert model.history[-1]["call_id"] == "c1"
