"""Tools that change something."""
from agent.safety import result
from agent.status_tools import git


def create_branch(repo, name):
    if name.startswith("-") or not git(repo, "check-ref-format", "--branch", name)["ok"]:
        return result(False, f'"{name}" is not a valid branch name.')
    done = git(repo, "switch", "-c", name)
    return result(done["ok"], done["output"])