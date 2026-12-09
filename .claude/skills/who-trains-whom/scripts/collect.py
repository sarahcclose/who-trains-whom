#!/usr/bin/env python3
"""Who's training whom? Collector.

Reads your local Claude Code records and, if you add it, your claude.ai data export
(which also holds your Claude desktop app chats). Writes two files:
  out/metrics.json  counts only: no prompt text, no reply text
  out/digest.md     short redacted samples the review reads: pushback/reply pairs,
                    idea arcs and temper moments (300-char cap, secrets blanked by shape)

Read-only. Offline. Python 3.9+ standard library only.

    python3 -I collect.py --dry-run in
    python3 -I collect.py --out out/metrics.json --digest out/digest.md --year 2026 in
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import re
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

C = collections.Counter
SKIP_PREFIX = ('{"type":"api-request', '{"type":"data-flow', '{"type":"file-history', '{"type":"artifact-')
MAX_MEMBER_BYTES = 2 * 1024**3

# ---------- redaction (shape-based) ----------
REDACTIONS = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(-----END [A-Z ]*PRIVATE KEY-----|$)", re.S), "[private key]"),
    (re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\s*[:=]\s*['\"]?[^\s'\"]{6,}"), "[name=value]"),
    (re.compile(r"(?i)\b(password|passwd|passphrase|passcode|pin|pw|secret|token|api ?key|key)\b(\W{0,4})\S+"), r"\1\2[redacted]"),
    (re.compile(r"(?=[A-Za-z0-9+/_.:=-]*\d)(?=[A-Za-z0-9+/_.:=-]*[A-Za-z])[A-Za-z0-9+/_.:=-]{12,}"), "[token]"),
    (re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+"), "[email]"),
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "[ip]"),
    (re.compile(r"(https?://[^/\s]+)[^\s]*"), r"\1/…"),
    (re.compile(r"(?:/home|/Users)/[^/\s]+"), "~"),
    (re.compile(r"(?i)[a-z]:[\\/]+Users[\\/]+[^\\/\s]+"), "~"),
]
SECRET_RES = [re.compile(p) for p in (
    r"sk-ant-[A-Za-z0-9_-]{20,}", r"sk-[A-Za-z0-9]{32,}", r"gh[pousr]_[A-Za-z0-9]{30,}",
    r"github_pat_[A-Za-z0-9_]{40,}", r"AKIA[0-9A-Z]{16}", r"xox[abprs]-[A-Za-z0-9-]{10,}",
    r"eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{10,}",
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----", r"AIza[0-9A-Za-z_-]{35}",
)]


def redact(t: str, cap: int = 300) -> str:
    for r, rep in REDACTIONS:
        t = r.sub(rep, t)
    t = re.sub(r"\s+", " ", t).strip()
    return t[:cap] + ("…" if len(t) > cap else "")


# ---------- what you bring to Claude ----------
PUSH = {
    "facts": r"\b(actually|btw|fyi|for context|just so you know|no longer|left the company|we (don'?t|do not) (use|have)|that'?s not how)\b",
    "catch": r"^(no|nope|wrong|wait|hang on|hold on)\b|\b(that'?s (not|wrong)|you missed|you'?re missing|not right|isn'?t right|doesn'?t add up|that is not)\b",
    "expand": r"\b(what if|could we|can we also|what about|and also|how about|take (it|this) further|go further)\b",
    "interrogate": r"\b(why (did|do|would|is|are)|what does that mean|how do you know|are you sure|did you (check|verify|look|search)|what do you mean|who is doing)\b",
    "standards": r"\b(not (good|great) enough|needs? to be right|good enough|isn'?t (good|great|right)|not great|not quite|too (generic|corporate|long|wordy|salesy)|sounds (like )?ai|isn'?t really great)\b",
    "anchor": r"\b(the (whole )?point (is|of)|the goal (is|here)|our strategy|the vision|ultimately|bigger picture|north star|what matters (here|is))\b",
}
PUSH_RES = {k: re.compile(p, re.I) for k, p in PUSH.items()}
ADOPT = re.compile(r"\b(sounds (good|great|useful)|that'?s (great|perfect|smart|useful|helpful)|love (it|that|this)|good (idea|call|catch|point)|great (idea|call|catch|point)|makes sense|i didn'?t (know|think of)|build it|let'?s do (it|that)|go for it|yes,? (do|build|run|send|publish) it)\b", re.I)
READBACK = re.compile(r"\b(read (the |my )?(handoff|memory|notes|context)|read .{0,40} first|what do you remember|session handoff|pick up where)\b", re.I)

# ---------- temper, highest tier wins ----------
TEMPER = [
    ("meltdown", re.compile(r"\b(wtf|fuck\w*|shit\w*|bullshit|gibberish|beyond frustrating|are you kidding|i give up|for the love of)\b", re.I)),
    ("raised", re.compile(r"(\b(DUDE|STOP|NOT|NEVER|AGAIN|WRONG|PLEASE|WHY|LISTEN|ONLY|EVERY|SERIOUSLY)\b|!{2,}|\?{2,}|\b(i have told you|i'?ve told you|how many times|i already told)\b)")),
    ("mild", re.compile(r"\b(hang on|hold on|come on|ugh|sigh|seriously|still not|still don'?t|i (said|told you)|again\?|crap|damn|jee+z|useless|ridiculous|frustrat\w*)\b", re.I)),
]

# ---------- Claude-isms ----------
ISMS = [
    ("You're absolutely right", r"you'?re absolutely right"),
    ("You're right", r"you'?re right\b"),
    ("Great question", r"great question"),
    ("Good catch", r"good catch|great catch"),
    ("Fair point", r"fair point|fair enough"),
    ("Here's the thing", r"here'?s the thing"),
    ("It's worth noting", r"(it'?s )?worth noting"),
    ("Perfect!", r"\bperfect!"),
    ("Excellent", r"\bexcellent\b"),
    ("Absolutely", r"(?<!you're )(?<!youre )\babsolutely\b(?! right)"),
    ("I apologize", r"\bi apologi[sz]e\b|\bsorry\b"),
    ("Honest / honestly", r"\bhonest(ly)?\b"),
    ("And honestly?", r"\band honestly\?"),
    ("One honest caveat", r"\bone honest (caveat|note|answer|thing)\b"),
    ("Delve", r"\bdelv(e|es|ing)\b"),
    ("Ha", r"(^|\s)ha[,.!]"),
    ("This isn't X; it's Y", r"\b(this|it|that)(?:'?s| is) not\b[^.!?\n]{1,60}?[;,:—–-]\s*(?:it'?s|this is|that'?s|it is)\b|\b(this|it|that) isn'?t\b[^.!?\n]{1,60}?[;,:—–-]\s*(?:it'?s|this is|that'?s|it is)\b"),
    ("What's actually different", r"\bwhat'?s actually (different|happening|going on|new)\b"),
    ("Gently push back", r"\bgently push back\b|\bpush back gently\b"),
    ("This matters because", r"\bthis matters because\b|\bwhy this matters\b"),
    ("Helps to understand", r"\b(it )?helps to understand\b"),
    ("Sit with", r"\bsit(ting)? with\b"),
    ("Unpack", r"\bunpack(ing|ed)?\b"),
    ("Lean into", r"\blean(ing|s)? into\b"),
    ("Double-click on", r"\bdouble-click(ing)? (on|into) (that|this|what|the (idea|point|question|piece))\b"),
    ("Adds another layer", r"\badds? (another|a new|an extra) (layer|dimension)\b"),
    ("Load-bearing", r"load-bearing"),
    ("Substrate", r"\bsubstrate\b"),
    ("Throughline", r"\bthrough-?line\b"),
    ("Quietly", r"\bquietly\b"),
    ("Genuinely", r"\bgenuine(ly)?\b"),
    ("That's genuinely impressive", r"\bgenuinely impressive\b"),
    ("No small feat", r"\bno small feat\b"),
    ("Carries", r"\bcarries\b"),
]
ISM_RES = [(k, re.compile(p, re.I | re.M)) for k, p in ISMS]
CONCEDE = re.compile(r"^\W*(you'?re (absolutely |totally |completely )?(right|correct)|good (catch|call|point)|great (catch|point)|fair (point|enough)|my (mistake|bad)|sorry|i apologi[sz]e|you'?re not wrong|that'?s (a )?(fair|good|great) (point|catch|call)|got it|understood)", re.I)
HOLD = re.compile(r"^\W*(actually|i'?d push back|i disagree|not quite|i don'?t think|i'?d (keep|stick|argue)|respectfully|one (concern|caution)|before (i|we) do that|i'?m not sure that)", re.I)

# ---------- things made: matched on the tool-name suffix ----------
SHIP = {
    "pages published": ("publish_version", "publish_files", "edit_version"),
    "apps created or deployed": ("create_project", "deploy_project", "remix_project"),
    "messages sent through connectors": ("send_message", "slack_send_message", "reply", "forward"),
    "docs and files created in connected apps": ("create_new_file_with_markdown", "createConfluencePage", "create_draft", "create_form"),
}
SYSTEM_STARTS = ("Another Claude session", "Base directory for", "[Request interrupt", "This session is being continued", "Caveat:")
PASTE = re.compile(r"<pasted_content[^>]*>.*?(</pasted_content[^>]*>|$)", re.S)
IMG = re.compile(r"\[Image[^\]]*\]")


def parse_ts(s, zone):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).astimezone(zone)
    except ValueError:
        return None


def temper_tier(t: str):
    for name, rx in TEMPER:
        if rx.search(t):
            return name
    return None


def spread(items, n):
    items = list(items)
    if len(items) <= n:
        return items
    return [items[round(i * (len(items) - 1) / (n - 1))] for i in range(n)]


# ---------- source 1: Claude Code session records ----------
def code_typed(d):
    if d.get("type") != "user" or d.get("isMeta") or d.get("isCompactSummary"):
        return None
    c = (d.get("message") or {}).get("content")
    if isinstance(c, str):
        t = c
    elif isinstance(c, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
            return None
        t = " ".join(str(b.get("text", "")) for b in c if isinstance(b, dict) and b.get("type") == "text")
    else:
        return None
    t = t.strip()
    if not t or t.startswith(SYSTEM_STARTS) or (t.startswith("<") and not t.startswith("<pasted_content")):
        return None
    t = IMG.sub("", PASTE.sub("[pasted text]", t)).strip()
    return t or None


def load_code(home: Path, ok, zone, extra: C):
    """Main-session events in order: ('user'|'assistant'|'tool'|'compact', ts, payload)."""
    sessions = collections.defaultdict(list)
    seen = set()
    for fp in sorted(glob.glob(str(home / "projects" / "**" / "*.jsonl"), recursive=True)):
        is_sub = "subagents" in Path(fp).parts
        try:
            fh = open(fp, encoding="utf-8", errors="replace")
        except OSError:
            continue
        with fh:
            for line in fh:
                if line.startswith(SKIP_PREFIX):
                    continue
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                u = d.get("uuid")
                if not u or u in seen:
                    continue
                seen.add(u)
                ts = parse_ts(d.get("timestamp"), zone)
                if not ok(ts):
                    continue
                if is_sub:
                    if d.get("type") == "assistant":
                        extra["subagent_tool_calls"] += sum(1 for b in (d.get("message") or {}).get("content") or []
                                                            if isinstance(b, dict) and b.get("type") == "tool_use")
                    continue
                ev = sessions["code:" + str(d.get("sessionId"))]
                if d.get("type") == "system" and d.get("subtype") == "compact_boundary":
                    ev.append(("compact", ts, None))
                elif d.get("type") == "assistant":
                    for b in (d.get("message") or {}).get("content") or []:
                        if isinstance(b, dict) and b.get("type") == "tool_use":
                            ev.append(("tool", ts, (str(b.get("name", "?")), b.get("input") or {})))
                    txt = " ".join(str(b.get("text", "")) for b in (d.get("message") or {}).get("content") or []
                                   if isinstance(b, dict) and b.get("type") == "text").strip()
                    if txt:
                        ev.append(("assistant", ts, txt))
                else:
                    t = code_typed(d)
                    if t:
                        ev.append(("user", ts, t))
    return sessions


# ---------- source 2: claude.ai export (web, desktop and mobile chats) ----------
def export_loaders(paths):
    for p in paths:
        if p.is_dir():
            yield from export_loaders(sorted(x for x in p.iterdir() if x.is_dir() or x.suffix in (".zip", ".json")))
        elif p.suffix == ".json" and p.name == "conversations.json":
            yield p.name, (lambda p=p: json.loads(p.read_text(encoding="utf-8")))
        elif p.suffix == ".zip":
            try:
                z = zipfile.ZipFile(p)
            except zipfile.BadZipFile:
                print(f"skip (not a zip): {p.name}", file=sys.stderr)
                continue
            for info in z.infolist():
                n = info.filename
                if info.file_size > MAX_MEMBER_BYTES or ".." in n or n.startswith("/"):
                    continue
                if n.rsplit("/", 1)[-1] == "conversations.json":
                    yield f"{p.name}:{n}", (lambda z=z, n=n: json.loads(z.read(n)))


def chat_text(m) -> str:
    blocks = m.get("content") or []
    txt = " ".join(str(b.get("text", "")) for b in blocks if isinstance(b, dict) and b.get("type") == "text").strip()
    return txt or str(m.get("text") or "").strip()


def load_chat(paths, ok, zone):
    sessions = {}
    found = 0
    for name, load in export_loaders(paths):
        found += 1
        try:
            data = load()
        except (ValueError, OSError, zipfile.BadZipFile) as e:
            print(f"skip unreadable {name}: {type(e).__name__}", file=sys.stderr)
            continue
        for c in data if isinstance(data, list) else []:
            if not isinstance(c, dict) or not c.get("uuid") or ("chat:" + c["uuid"]) in sessions:
                continue
            ev = []
            for m in c.get("chat_messages") or []:
                if not isinstance(m, dict):
                    continue
                ts = parse_ts(m.get("created_at"), zone)
                if not ok(ts):
                    continue
                if m.get("sender") == "human":
                    t = chat_text(m)
                    if t:
                        ev.append(("user", ts, t))
                else:
                    for b in m.get("content") or []:
                        if isinstance(b, dict) and b.get("type") == "tool_use":
                            ev.append(("tool", ts, (str(b.get("name") or "?"), b.get("input") or {})))
                    t = chat_text(m)
                    if t:
                        ev.append(("assistant", ts, t))
            if ev:
                sessions["chat:" + c["uuid"]] = ev
    return sessions, found


def server_of(name: str):
    if name.startswith("mcp__"):
        parts = name.split("__")
        return parts[1] if len(parts) > 2 else None
    if ":" in name:
        return name.split(":", 1)[0]
    return None


def main() -> None:
    ap = argparse.ArgumentParser(allow_abbrev=False, description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("export", nargs="*", help="claude.ai export zips, a folder of them, or conversations.json (optional)")
    ap.add_argument("--claude-home", default=str(Path.home() / ".claude"))
    ap.add_argument("--out", default="out/metrics.json")
    ap.add_argument("--digest", default="out/digest.md")
    ap.add_argument("--year", type=int)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.year and not 2020 <= a.year <= 2100:
        sys.exit("collect: --year out of range")
    home = Path(a.claude_home).expanduser()
    exp = [Path(x).expanduser() for x in a.export]
    if a.dry_run:
        print(f"would read: {home / 'projects'} session records, {home / 'history.jsonl'}, memory file types")
        print(f"claude.ai export files found: {sum(1 for _ in export_loaders([p for p in exp if p.exists()]))}")
        print(f"would write: {Path(a.out).resolve()} (counts) and {Path(a.digest).resolve()} (redacted samples)")
        return
    zone = datetime.now().astimezone().tzinfo
    ok = lambda ts: ts is not None and (not a.year or ts.year == a.year)
    extra = C()
    sessions = dict(load_code(home, ok, zone, extra)) if home.is_dir() else {}
    chat, n_export = load_chat([p for p in exp if p.exists()], ok, zone)
    sessions.update(chat)

    led, temper, temper_m, isms, ship, src_p, src_s = C(), C(), C(), C(), C(), C(), C()
    month_p, month_t = C(), C()
    adopt = readback = tool_calls = compactions = asst_words = em_dashes = 0
    post = {"prompts": 0, "temper": 0}
    rest = {"prompts": 0, "temper": 0}
    pairs, moments, all_days = [], [], set()
    servers_all, tools_all = set(), set()
    per = {}
    code_first = None
    for sid, ev in sessions.items():
        src = sid.split(":", 1)[0]
        ev.sort(key=lambda e: e[1])
        servers, tools, prompts = set(), set(), []
        pending, after = None, 0
        for kind, ts, x in ev:
            if kind == "compact":
                compactions += 1
                after = 20
            elif kind == "tool":
                name, inp = x
                tool_calls += 1
                month_t[ts.strftime("%Y-%m")] += 1
                tools.add(name)
                sv = server_of(name)
                if sv:
                    servers.add(sv)
                suffix = name.split("__")[-1]
                for label, names in SHIP.items():
                    if suffix in names:
                        ship[label] += 1
                if name == "Write":
                    ship["files written"] += 1
                if name in ("artifacts",) and str(inp.get("command")) == "create":
                    ship["artifacts made in chat"] += 1
                if name in ("create_file", "present_files") and src == "chat":
                    ship["files made in chat"] += 1
                if name in ("Bash", "PowerShell"):
                    cmd = str(inp.get("command", ""))
                    ship["git commits"] += len(re.findall(r"\bgit commit\b", cmd))
                    ship["pull requests opened"] += len(re.findall(r"\bgh pr create\b", cmd))
            elif kind == "assistant":
                asst_words += len(x.split())
                em_dashes += x.count("—")
                for k, rx in ISM_RES:
                    isms[k] += len(rx.findall(x))
                if pending is not None and "reply" not in pending:
                    pending["reply"] = x
                    pending["opener"] = "conceded" if CONCEDE.search(x) else "held" if HOLD.search(x) else "other"
            elif kind == "user":
                t = x
                if src == "code":
                    code_first = ts.date() if code_first is None or ts.date() < code_first else code_first
                prompts.append((ts, t))
                src_p[src] += 1
                all_days.add(ts.date())
                month_p[ts.strftime("%Y-%m")] += 1
                kinds = [k for k, rx in PUSH_RES.items() if rx.search(t)]
                for k in kinds:
                    led[k] += 1
                adopt += bool(ADOPT.search(t))
                readback += bool(READBACK.search(t))
                tier = temper_tier(t)
                if src == "code":
                    b = post if after > 0 else rest
                    b["prompts"] += 1
                    b["temper"] += bool(tier)
                    after = max(0, after - 1)
                if tier:
                    temper[tier] += 1
                    temper_m[ts.strftime("%Y-%m")] += 1
                    moments.append(({"meltdown": 0, "raised": 1, "mild": 2}[tier], ts, tier, src, t))
                pushy = [k for k in kinds if k in ("facts", "catch", "interrogate", "standards")] or ([tier] if tier else [])
                pending = {"ts": ts, "kinds": pushy, "prompt": t, "src": src} if pushy else None
                if pending:
                    pairs.append(pending)
        if prompts:
            src_s[src] += 1
            per[sid] = {"src": src, "prompts": prompts, "first": prompts[0][0], "last": prompts[-1][0], "servers": servers}
        servers_all |= servers
        tools_all |= tools

    # Terminal-only prompts from before the session records start.
    hist_extra = 0
    hp = home / "history.jsonl"
    if hp.exists():
        with hp.open(encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                    ts = datetime.fromtimestamp(int(d["timestamp"]) / 1000, tz=timezone.utc).astimezone(zone)
                except (ValueError, KeyError, TypeError):
                    continue
                t = str(d.get("display", "")).strip()
                if not ok(ts) or not t or t.startswith("/") or (code_first and ts.date() >= code_first):
                    continue
                hist_extra += 1
                src_p["code"] += 1
                all_days.add(ts.date())
                month_p[ts.strftime("%Y-%m")] += 1

    n_prompts = sum(src_p.values())
    if not n_prompts:
        sys.exit("collect: no prompts found in the chosen window")

    mem = [m for m in glob.glob(str(home / "projects" / "*" / "memory" / "*.md")) if Path(m).name.upper() != "MEMORY.MD"]
    lessons = 0
    for m in mem:
        try:
            with open(m, encoding="utf-8", errors="replace") as fh:
                head = fh.read(600)
        except OSError:
            continue
        if re.search(r"(?m)^\s*type:\s*feedback\b", head) or Path(m).name.startswith("feedback"):
            lessons += 1

    replied = [p for p in pairs if p.get("reply")]
    op = C(p["opener"] for p in replied)
    code_sizes = sorted(len(s["prompts"]) for s in per.values() if s["src"] == "code")
    spans = [(s["last"] - s["first"]).total_seconds() / 86400 for s in per.values()]
    you_total = sum(led[k] for k in PUSH) + lessons
    rate = lambda b: round(1000 * b["temper"] / b["prompts"], 1) if b["prompts"] else None
    ks = sorted(month_p)
    metrics = {
        "schema": "who-trains-whom-metrics/1",
        "generated": datetime.now(zone).isoformat(timespec="minutes"),
        "window": {"year": a.year},
        "coverage": {"claude_code_from": str(code_first) if code_first else None, "terminal_only_prompts_before_that": hist_extra,
                     "claude_ai_export_files": n_export},
        "totals": {"prompts": n_prompts, "prompts_claude_code": src_p["code"], "prompts_claude_ai": src_p["chat"],
                   "sessions_claude_code": src_s["code"], "conversations_claude_ai": src_s["chat"],
                   "active_days": len(all_days), "tool_calls": tool_calls,
                   "subagent_tool_calls": extra["subagent_tool_calls"], "compactions": compactions},
        "ledger": {
            "you_to_claude": {**{k: led[k] for k in PUSH}, "lessons_that_stuck": lessons, "total": you_total},
            "claude_to_you": {"ideas_adopted": adopt, "total": adopt},
            "memory_files": len(mem), "readback_prompts": readback,
        },
        "agreeability": {"pushbacks": len(pairs), "replies_seen": len(replied), "conceded_openers": op["conceded"],
                         "held_openers": op["held"], "other_openers": op["other"],
                         "concede_pct": round(100 * op["conceded"] / len(replied), 1) if replied else None},
        "temper": {"mild": temper["mild"], "raised": temper["raised"], "meltdown": temper["meltdown"],
                   "total": sum(temper.values()), "per_1k_prompts": round(1000 * sum(temper.values()) / n_prompts, 1),
                   "after_compaction_per_1k": rate(post), "elsewhere_per_1k": rate(rest),
                   "after_compaction_prompts": post["prompts"]},
        "isms": dict(isms.most_common()),
        "em_dashes": em_dashes, "em_dashes_per_1k_words": round(1000 * em_dashes / max(asst_words, 1), 1),
        "claude_words": asst_words,
        "shipped": dict(ship.most_common()),
        "range": {"connector_servers": len(servers_all), "distinct_tools": len(tools_all),
                  "max_servers_in_one_session": max((len(s["servers"]) for s in per.values()), default=0),
                  "sessions_with_3plus_servers": sum(len(s["servers"]) >= 3 for s in per.values())},
        "sessions": {"claude_code_median_prompts": code_sizes[len(code_sizes) // 2] if code_sizes else 0,
                     "longest_thread_prompts": max((len(s["prompts"]) for s in per.values()), default=0),
                     "threads_over_7_days": sum(x > 7 for x in spans)},
        "series": {
            "prompts_by_month": {"months": ks, "values": [month_p[k] for k in ks]},
            "temper_by_month": {"months": ks, "values": [temper_m[k] for k in ks]},
            "tool_calls_by_month": {"months": sorted(month_t), "values": [month_t[k] for k in sorted(month_t)]},
        },
    }
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(metrics, indent=1), encoding="utf-8")

    label = {"code": "Claude Code", "chat": "claude.ai"}
    L = ["# Digest (redacted)\n",
         "Short samples only. Secrets, emails, links, long tokens and home paths blanked by shape.\n",
         f"\n## Pushback and Claude's reply ({min(60, len(replied))} of {len(replied)}, spread across the year)\n",
         "Grade each: EARNED (your point added something real and the work changed), CAVED (Claude agreed with no new reason, "
         "or dropped a position that was right), HELD (Claude disagreed and gave a reason).\n"]
    for i, p in enumerate(spread(sorted(replied, key=lambda x: x["ts"]), 60), 1):
        L.append(f"\n### P{i} · {p['ts'].date()} · {label[p['src']]} · {', '.join(p['kinds'])}")
        L.append(f"- You: {redact(p['prompt'])}")
        L.append(f"- Claude: {redact(p['reply'], 400)}")
    L.append("\n## Idea arcs (the 12 biggest threads: start, middle, end)\n")
    big = sorted((s for s in per.values() if len(s["prompts"]) >= 8), key=lambda s: -len(s["prompts"]))[:12]
    for j, s in enumerate(sorted(big, key=lambda s: s["first"]), 1):
        ps = s["prompts"]
        pick = ps[:3] + spread(ps[3:-2], 3) + ps[-2:]
        L.append(f"\n### Arc {j} · {label[s['src']]} · {s['first'].date()} to {s['last'].date()} · {len(ps)} prompts")
        L.extend(f"- {redact(t, 250)}" for _, t in pick)
    L.append("\n## Temper moments (hottest first, up to 12)\n")
    for _, ts, tier, src, t in sorted(moments, key=lambda m: (m[0], m[1]))[:12]:
        L.append(f"- {ts.date()} · {label[src]} · {tier}: {redact(t, 200)}")
    body = "\n".join(L) + "\n"
    for r in SECRET_RES:
        body = r.sub("[secret]", body)
    dg = Path(a.digest)
    dg.parent.mkdir(parents=True, exist_ok=True)
    dg.write_text(body, encoding="utf-8")
    print(f"wrote {out} and {dg}: {n_prompts} prompts ({src_p['code']} Claude Code, {src_p['chat']} claude.ai), "
          f"{len(pairs)} pushbacks, {sum(temper.values())} temper moments")
    print(f"coverage: Claude Code from {code_first}; {hist_extra} terminal-only prompts before that; "
          f"{n_export} claude.ai export file(s), {src_s['chat']} conversations in window")


if __name__ == "__main__":
    main()
