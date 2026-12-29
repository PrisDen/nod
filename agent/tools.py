"""The list of tools the model is allowed to ask for."""
from agent import action_tools as actions
from agent.checks import run_checks
from agent.explain import explain_failure, explain_question
from agent.status_tools import git_status

NO_INPUT = {"type": "object", "properties": {}}

TOOLS = {
    "git_status": {
        "description": "Show the current branch and the changed files.",
        "parameters": NO_INPUT,
        "question": None,
        "run": git_status,
    },
    "run_checks": {
        "description": "Check for passwords, lint and tests. Use when asked if code is ready or tested.",
        "parameters": NO_INPUT,
        "question": None,
        "run": run_checks,
    },
    "explain_failure": {
        "description": "Get the error and nearby lines for the last failed lint or tests.",
        "parameters": NO_INPUT,
        "question": explain_question,
        "run": explain_failure,
        "quiet": True,
    },
    "create_branch": {
        "description": "Create a new git branch and switch to it.",
        "parameters": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "Branch name"}},
            "required": ["name"],
        },
        "question": actions.create_branch_question,
        "run": actions.create_branch,
    },
    "commit": {
        "description": "Commit the listed changed files. Call git_status first.",
        "parameters": {
            "type": "object",
            "properties": {
                "files": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Exact file paths from git_status, not folders",
                },
                "message": {"type": "string", "description": "Short English message. Leave out if unsure"},
            },
            "required": ["files"],
        },
        "question": actions.commit_question,
        "run": actions.commit,
    },
    "connect": {
        "description": "Connect this folder to a GitHub repository as origin.",
        "parameters": {
            "type": "object",
            "properties": {"url": {"type": "string", "description": "The link the user gave"}},
            "required": ["url"],
        },
        "question": actions.connect_question,
        "run": actions.connect,
    },
    "pull": {
        "description": "Get new commits from GitHub and put local commits on top.",
        "parameters": NO_INPUT,
        "question": actions.pull_question,
        "run": actions.pull,
    },
    "push": {
        "description": "Push the current branch to origin.",
        "parameters": NO_INPUT,
        "question": actions.push_question,
        "run": actions.push,
    },
}