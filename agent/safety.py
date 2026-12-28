"""Approvals and output limits. The model cannot skip these."""
MAX_OUTPUT = 20_000


def approve(question):
    try:
        return input(f"{question} (y/n) ").strip() == "y"
    except (EOFError, KeyboardInterrupt):
        print()
        return False


def result(ok, output):
    return {
        "ok": ok,
        "output": output[:MAX_OUTPUT],
        "truncated": len(output) > MAX_OUTPUT,
    }