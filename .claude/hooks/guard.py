#!/usr/bin/env python3
"""Who's-training-whom guard (PreToolUse). Active only inside this folder. Allowlist, not blocklist.
Design borrowed from a friend's year-review guard, extended for Windows (PowerShell) and the
Claude desktop app.

Shell (Bash or PowerShell) may run only:
  - one of the review's own scripts:  py -3 [-I] | python3 [-I] | python [-I]
        .claude/skills/who-trains-whom/scripts/<collect.py|build_board.py> ...
    with any --out / --digest / --export-compare inside out/
  - simple viewing commands on paths inside this folder (not in/)
Shell syntax is refused: $ ` \\ and newlines anywhere; ; & | < > ( ) { } * ? [ ] ~ # ! outside quotes.
Read, Grep and Glob stay in this folder and out of in/. Write and Edit stay in out/.
Web tools, subagents and connectors are refused. Exit 2 blocks the call and tells Claude why.
"""
import json
import os
import re
import shlex
import sys

try:
    ev = json.load(sys.stdin)
except ValueError:
    print("Blocked by the who-trains-whom guard: unreadable hook input.", file=sys.stderr)
    sys.exit(2)
tool = ev.get("tool_name", "")
inp = ev.get("tool_input") or {}


def norm(p):
    return os.path.normcase(os.path.realpath(p))


proj = norm(os.environ.get("CLAUDE_PROJECT_DIR") or ev.get("cwd") or os.getcwd())
OUT = os.path.join(proj, "out")
IN = os.path.join(proj, "in")
SCRIPTS = os.path.join(proj, ".claude", "skills", "who-trains-whom", "scripts")
OWN = {"collect.py", "build_board.py"}
VIEW = {"ls", "dir", "cat", "type", "head", "tail", "wc", "pwd", "date", "open", "start",
        "get-childitem", "get-content", "get-location", "invoke-item"}
PATH_OPTS = ("--out", "--digest", "--export-compare")


def plain(cmd):
    if re.search(r"[$`\\\n\r]", cmd):
        return False
    q = None
    for c in cmd:
        if q:
            if c == q:
                q = None
        elif c in "'\"":
            q = c
        elif c in ";&|<>(){}*?[]~#!":
            return False
    return q is None


def block(why):
    print("Blocked by the who-trains-whom guard: " + why, file=sys.stderr)
    sys.exit(2)


def real(path):
    p = os.path.expanduser(str(path))
    return norm(p if os.path.isabs(p) else os.path.join(proj, p))


def inside(path, base=proj):
    p = real(path)
    return p == base or p.startswith(base + os.sep)


def viewable(path):
    return inside(path) and not inside(path, IN)


if tool in ("Bash", "PowerShell"):
    cmd = str(inp.get("command", "")).strip()
    if not plain(cmd):
        block("shell syntax isn't allowed here; run one plain command with forward slashes.")
    try:
        argv = shlex.split(cmd)
    except ValueError:
        block("couldn't parse that command.")
    if not argv:
        block("empty command.")
    exe = os.path.basename(argv[0]).lower()
    if exe.endswith(".exe"):
        exe = exe[:-4]
    if re.fullmatch(r"python(3(\.\d+)?)?|py", exe):
        rest = argv[1:]
        if exe == "py" and rest[:1] and re.fullmatch(r"-3(\.\d+)?", rest[0]):
            rest = rest[1:]
        if rest[:1] == ["-I"]:
            rest = rest[1:]
        if not rest or rest[0].startswith("-"):
            block("Python may only run the review's own scripts.")
        script = real(rest[0])
        if os.path.dirname(script) != SCRIPTS or os.path.basename(script) not in OWN:
            block("Python may only run the review's own scripts.")
        args = rest[1:]
        for i, a in enumerate(args):
            if "=" in a and a.startswith("--"):
                block("write options as '--name VALUE' with a space.")
            if a in PATH_OPTS and i + 1 < len(args) and not inside(args[i + 1], OUT):
                block(a + " must point inside out/.")
            if a.startswith("--claude-home"):
                block("--claude-home isn't allowed here.")
    elif exe in VIEW:
        for a in argv[1:]:
            if not a.startswith("-") and not viewable(a):
                block("only files inside this folder, outside in/, can be listed or viewed.")
    else:
        block("only the review's scripts and simple viewing commands run here.")
elif tool in ("Read", "NotebookRead"):
    if not viewable(inp.get("file_path") or inp.get("notebook_path") or ""):
        block("reads stay inside this folder, outside in/; use out/metrics.json and out/digest.md.")
elif tool in ("Grep", "Glob"):
    if not viewable(inp.get("path") or proj) or (tool == "Grep" and not inp.get("path")):
        block("search a specific folder here, such as out or .claude, not the whole folder or in/.")
    pat = str(inp.get("pattern", ""))
    if tool == "Glob" and (os.path.isabs(pat) or pat.startswith("~") or ".." in pat or "in/" in pat or pat.startswith("**")):
        block("searches stay inside this folder.")
elif tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
    if not inside(inp.get("file_path") or inp.get("notebook_path") or "", OUT):
        block("writes stay inside out/.")
elif tool in ("Skill", "TodoWrite", "AskUserQuestion", "ToolSearch") or tool.startswith("mcp__ccd_turn__"):
    pass
else:
    block(tool + " isn't used by this review.")
sys.exit(0)
