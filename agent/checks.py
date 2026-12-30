"""Password scan, lint and tests. Details stay on your screen; the model gets a summary."""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree

from agent.safety import approve, result

SECRET_PATTERNS = {
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "AWS key": r"AKIA[0-9A-Z]{16}",
    "GitHub token": r"gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{22}",
    "Google key": r"AIza[0-9A-Za-z_\-]{35}|AQ\.[0-9A-Za-z_\-]{30}",
    "AI service key": r"\bsk-[A-Za-z0-9_\-]{20}",
    "Slack token": r"xox[baprs]-[A-Za-z0-9\-]{10}",
    "password or secret": r"""(?i)(password|passwd|secret|api_?key|token)\w*["']?\s*[:=]\s*["'][^"'\s]{8,}["']""",
}

# Failures from the last check, as (file, line, message). Not sent anywhere by itself.
PROBLEMS = []

API_KEYS = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY")


def run(repo, command, timeout=60):
    env = {k: v for k, v in os.environ.items() if k not in API_KEYS}
    env["PYTHONDONTWRITEBYTECODE"] = "1"  # do not leave new files in the project
    return subprocess.run(
        command, check=False, cwd=repo, env=env, capture_output=True,
        text=True, errors="replace", timeout=timeout,
    )


# Password scan

def secret_kinds(line):
    return [kind for kind, pattern in SECRET_PATTERNS.items() if re.search(pattern, line)]


def is_env_file(path):
    name = path.rsplit("/", 1)[-1]
    return name == ".env" or (name.startswith(".env.") and not name.endswith(("example", "sample")))


def scan_diff(diff, commit="not committed"):
    """Look at added lines only, and remember where each one is."""
    found, path, number, in_hunk = [], "", 0, False
    for line in diff.split("\n"):
        if line.startswith("commit "):
            commit, in_hunk = line.split()[1], False
        elif line.startswith("diff "):
            in_hunk = False
        elif not in_hunk and line.startswith("+++ b/"):
            path = line[6:].rstrip("\t")
            if is_env_file(path):
                found.append(f"{path} ({commit}): .env file")
        elif line.startswith("@@"):
            number, in_hunk = int(re.search(r"\+(\d+)", line).group(1)), True
        elif in_hunk and line.startswith("+"):
            found += [f"{path}:{number} ({commit}): {kind}" for kind in secret_kinds(line[1:])]
            number += 1
    return found


def scan_secrets(repo):
    options = ["--no-color", "--no-ext-diff", "--no-textconv", "--unified=0",
               "--src-prefix=a/", "--dst-prefix=b/"]
    # Every commit not yet on GitHub, including lines removed again later.
    log = run(repo, ["git", "log", "-p", "-m", "--format=commit %h", *options,
                     "HEAD", "--not", "--remotes=origin"])
    changes = run(repo, ["git", "diff", "HEAD", *options])
    if log.returncode or changes.returncode:
        raise ValueError("The password scan could not run: " + log.stderr + changes.stderr)
    found = scan_diff(log.stdout) + scan_diff(changes.stdout)

    new_files = run(repo, ["git", "ls-files", "-z", "--others", "--exclude-standard"])
    for path in filter(None, new_files.stdout.split("\0")):
        if is_env_file(path):
            found.append(f"{path} (not committed): .env file")
        file = repo / path
        if file.is_file() and file.stat().st_size < 1_000_000:
            for number, line in enumerate(file.read_text(errors="replace").split("\n"), 1):
                found += [f"{path}:{number} (not committed): {kind}" for kind in secret_kinds(line)]
    return found


# Lint and tests

def python_with(repo, module):
    """Prefer the project's own Python, then the one nod runs on."""
    for python in (str(repo / ".venv" / "bin" / "python"), sys.executable):
        if os.path.exists(python) and run(repo, [python, "-c", f"import {module}"]).returncode == 0:
            return python
    return None


def has_files(repo, *patterns):
    listed = run(repo, ["git", "ls-files", "--cached", "--others", "--exclude-standard", "--", *patterns])
    return bool(listed.stdout.strip())


def show(title, done):
    print(f"\n--- {title} ---\n{(done.stdout + done.stderr).strip()[-4000:]}")


def lint(repo):
    if not has_files(repo, "*.py"):
        return "not checked (no Python files)"
    python = python_with(repo, "ruff")
    if not python:
        return "not checked (ruff is not installed)"
    command = [python, "-m", "ruff", "check", "--no-cache", "."]
    done = run(repo, command, timeout=120)
    if done.returncode == 0:
        return "passed"
    show("ruff", done)
    remember_lint(run(repo, [*command, "--output-format=json"], timeout=120).stdout)
    return "failed"


def remember_lint(output):
    try:
        for item in json.loads(output):
            message = f"{item['code']}: {item['message']}"
            PROBLEMS.append((item["filename"], item["location"]["row"], message))
    except (ValueError, KeyError, TypeError):
        pass  # no explanation is available, the check still counts as failed


def tests(repo):
    if not has_files(repo, "test_*.py", "*/test_*.py", "*_test.py"):
        return "not checked (no tests found)"
    python = python_with(repo, "pytest")
    if not python:
        return "not checked (pytest is not installed)"
    if not approve(f"\nRun tests? Command: {python} -m pytest"):
        return "not checked (you said no)"
    with tempfile.TemporaryDirectory() as folder:
        report = Path(folder) / "report.xml"
        try:
            done = run(repo, [python, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                              f"--junit-xml={report}"], timeout=300)
        except subprocess.TimeoutExpired:
            return "failed (stopped after 5 minutes)"
        if done.returncode == 5:
            return "not checked (pytest found no tests)"
        show("pytest", done)
        if done.returncode == 0:
            return "passed"
        if report.exists():
            remember_tests(report)
    return "failed"


def remember_tests(report):
    for case in ElementTree.parse(report).iter("testcase"):
        for problem in [*case.findall("failure"), *case.findall("error")]:
            text = problem.text or ""
            places = re.findall(r"^([^\s:][^:\n]*\.py):(\d+):", text, re.MULTILINE)
            places += re.findall(r'File "([^"]+\.py)", line (\d+)', text)
            if places:
                path, line = places[-1]
                message = f"{case.get('name')}: {problem.get('message', '')}"
                PROBLEMS.insert(0, (path, int(line), message))  # tests are explained first


# All together

def check_all(repo):
    PROBLEMS.clear()
    secrets = scan_secrets(repo)
    uncommitted = bool(run(repo, ["git", "status", "--porcelain"]).stdout.strip())
    report = {"lint": lint(repo), "tests": tests(repo)}

    if secrets or any(value.startswith("failed") for value in report.values()):
        verdict = "NOT READY"
    elif uncommitted or any(value.startswith("not checked") for value in report.values()):
        verdict = "WARNINGS"
    else:
        verdict = "READY"

    print("\n=== Checks ===")
    print(f"Passwords: {'FOUND' if secrets else 'none found'}")
    for item in secrets:
        print(f"  {item}")
    print(f"Lint: {report['lint']}")
    print(f"Tests: {report['tests']}")
    if uncommitted:
        print("Uncommitted changes: yes, so lint and tests do not match what would be pushed")
    print(f"Verdict: {verdict}")

    report.update(passwords_found=bool(secrets), uncommitted=uncommitted, verdict=verdict)
    return report


def run_checks(repo):
    return result(True, str(check_all(repo)))