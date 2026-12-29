"""Runs the cycle: model asks for a tool, we run it, the result goes back."""
from agent.safety import approve

MAX_MODEL_CALLS = 20


def run_tool(tools, repo, call):
    tool = tools.get(call.name)
    if tool is None:
        return {"ok": False, "output": f"Unknown tool: {call.name}"}
    args = call.args or {}
    try:
        if tool["question"]:
            if not approve(tool["question"](repo, args)):
                return {"ok": False, "output": "Declined at the (y/n) prompt. Stop here."}
        result = tool["run"](repo, **args)
    except Exception as error:  # bad input from the model, git missing, etc.
        result = {"ok": False, "output": str(error)}
    if tool["question"] and not tool.get("quiet"):  # show the real outcome of every action
        print(result["output"])
    return result

def run_turn(model, tools, repo, message):
    text, calls = model.send(message)
    for _ in range(MAX_MODEL_CALLS - 1):
        if not calls:
            return text
        results = [(call, run_tool(tools, repo, call)) for call in calls]
        text, calls = model.send_results(results)
    if not calls:
        return text
    raise RuntimeError("Stopped: too many steps for one message.")