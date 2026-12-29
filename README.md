# nod

A terminal helper for git work. Talk to it in English or Hinglish, for example "push karde bhai". It never edits your code.

## Requirements
- macOS
- Python 3.15 or newer
- git and [uv](https://docs.astral.sh/uv/)
- A Gemini API key (only for chat and AI features)

## Install
```
git clone https://github.com/PrisDen/nod.git
uv tool install --editable ./nod --python 3.15
uv tool update-shell
```
Open a new terminal afterwards.

Put your key in `~/.config/github-agent/env`:
```
GEMINI_API_KEY=your-key
```
Then run `chmod 600 ~/.config/github-agent/env`.

## Use
Run these inside a git project.

| Command | What it does |
|---|---|
| `nod` | Chat in this folder |
| `nod <folder>` | Chat in another folder |
| `nod status` | Branch and changed files |
| `nod check` | Password scan, lint (ruff) and tests (pytest) |
| `nod commit` | Commit all changes, with a generated message |
| `nod commit "message"` | Commit all changes with your message |
| `nod branch <name>` | Create a branch and switch to it |
| `nod connect <link>` | Connect the folder to a GitHub repository |
| `nod pull` | Get new commits from GitHub |
| `nod push` | Run the checks, then push |

If GitHub has newer commits, `nod push` asks to pull them first.
In chat you can also ask why lint or tests failed.

## Safety
- Commit, branch, connect, pull and push happen only after you type `y`.
- Tests run only after you type `y`. They execute your project's code.
- A push is blocked if the scan finds what looks like a password or key. The scan can miss some.
- Pushing straight to `main`, `master` or `develop` shows a warning.
- There is no force push.

## What goes to Gemini
- What you type in chat, and results such as branch names, file names and git messages.
- **When you ask why something failed:** the error and nearby code lines, shown to you first.
- **For a generated commit message:** file names, function names and comments, shown to you first.

`nod status`, `check`, `branch`, `connect`, `pull`, `push` and `commit "message"` do not use Gemini.