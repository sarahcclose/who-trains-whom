#!/usr/bin/env python3
"""Who's training whom? Board builder.

    python3 -I build_board.py out/assessment.json --metrics out/metrics.json --compare compare --out out/board.html
    python3 -I build_board.py out/assessment.json --metrics out/metrics.json --share --out out/share.html
    python3 -I build_board.py out/assessment.json --metrics out/metrics.json --export-compare out/sarah.compare.json

--compare takes .compare.json files or a folder of them (everyone who sent theirs).
--share drops quotes, idea arcs, graded examples and evidence: safe to post.
--export-compare writes scores and counts only, no text: the file you send to others.
Read-only apart from the one file it writes. Offline. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "assets" / "board-template.html"
PLACEHOLDER = "/*__DATA__*/null"
SCHEMA_CMP = "who-trains-whom-compare/1"
SECRET_RES = [re.compile(p) for p in (
    r"sk-ant-[A-Za-z0-9_-]{20,}", r"sk-[A-Za-z0-9]{32,}", r"gh[pousr]_[A-Za-z0-9]{30,}",
    r"github_pat_[A-Za-z0-9_]{40,}", r"AKIA[0-9A-Z]{16}", r"xox[abprs]-[A-Za-z0-9-]{10,}",
    r"eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{10,}",
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----", r"AIza[0-9A-Za-z_-]{35}",
)]


def die(msg):
    print(f"build_board: {msg}", file=sys.stderr)
    sys.exit(2)


def load(p: Path) -> dict:
    try:
        d = json.loads(p.read_text(encoding="utf-8-sig"))  # tolerate a Windows byte-order mark
    except (OSError, ValueError) as e:
        die(f"cannot read {p}: {type(e).__name__}")
    if not isinstance(d, dict):
        die(f"{p} is not a JSON object")
    return d


def overall(dims):
    """Partnership counts double."""
    tot = w = 0
    for d in dims:
        s = d.get("score")
        if isinstance(s, (int, float)) and not isinstance(s, bool):
            k = 2 if d.get("group") == "partnership" else 1
            tot += k * s
            w += k
    return round(tot / w, 1) if w else None


def fun(metrics: dict) -> dict:
    t = metrics.get("totals") or {}
    led = metrics.get("ledger") or {}
    isms = sorted(((k, v) for k, v in (metrics.get("isms") or {}).items() if v and not k.startswith("Let me")), key=lambda kv: -kv[1])
    p = t.get("prompts") or 0
    return {
        "prompts": p,
        "you_to_claude_per_100": round(100 * ((led.get("you_to_claude") or {}).get("total") or 0) / p, 1) if p else None,
        "temper_per_1k": (metrics.get("temper") or {}).get("per_1k_prompts"),
        "meltdowns": (metrics.get("temper") or {}).get("meltdown"),
        "top_ism": isms[0][0] if isms else None,
        "em_dash_per_1k": metrics.get("em_dashes_per_1k_words"),
    }


def clean(s: str) -> str:
    for r in SECRET_RES:
        s = r.sub("[secret]", s)
    return s


def main():
    ap = argparse.ArgumentParser(allow_abbrev=False, description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("assessment")
    ap.add_argument("--metrics", required=True)
    ap.add_argument("--compare", nargs="*", default=[])
    ap.add_argument("--out", default="out/board.html")
    ap.add_argument("--share", action="store_true")
    ap.add_argument("--export-compare", metavar="OUT")
    a = ap.parse_args()
    data = load(Path(a.assessment))
    metrics = load(Path(a.metrics))
    for req in ("name", "headline", "dimensions"):
        if req not in data:
            die(f"assessment.json is missing '{req}' (see references/assessment-schema.md)")
    for d in data["dimensions"]:
        s = d.get("score")
        if s is not None and not (isinstance(s, (int, float)) and not isinstance(s, bool) and 0 <= s <= 10):
            die(f"dimension {d.get('id')!r}: score must be 0-10 or null")
    data["overall_score"] = overall(data["dimensions"])
    f = fun(metrics)
    ag = data.get("agreeability") or {}
    graded = sum(ag.get(k) or 0 for k in ("earned", "caved", "held"))
    f["cave_pct"] = round(100 * (ag.get("caved") or 0) / graded, 1) if graded else None
    data["fun"] = f

    if a.export_compare:
        cmp = {"schema": SCHEMA_CMP, "label": str(data["name"])[:40], "year": data.get("year"),
               "overall": data["overall_score"],
               "scores": {str(d["id"]): d.get("score") for d in data["dimensions"] if d.get("id") and isinstance(d.get("score"), (int, float))},
               "fun": f}
        body = json.dumps(cmp, indent=1, ensure_ascii=False)
        if any(r.search(body) for r in SECRET_RES):
            die("secret-shaped string in compare file; not writing")
        Path(a.export_compare).parent.mkdir(parents=True, exist_ok=True)
        Path(a.export_compare).write_text(body, encoding="utf-8")
        print(f"wrote {a.export_compare}: {len(cmp['scores'])} scores and fun counts, no text")
        return

    comps = []
    for c in a.compare:
        p = Path(c)
        for fp in sorted(p.glob("*.compare.json")) if p.is_dir() else [p]:
            d = load(fp)
            if d.get("schema") != SCHEMA_CMP:
                print(f"skip {fp.name}: not a who-trains-whom compare file", file=sys.stderr)
                continue
            if str(d.get("label")) == str(data["name"]):
                continue
            comps.append({"label": str(d.get("label", fp.stem))[:40],
                          "overall": d.get("overall") if isinstance(d.get("overall"), (int, float)) else None,
                          "scores": {str(k)[:40]: v for k, v in (d.get("scores") or {}).items() if isinstance(v, (int, float)) and 0 <= v <= 10},
                          "fun": {k: v for k, v in (d.get("fun") or {}).items() if isinstance(v, (int, float, str)) or v is None}})
    data["compare"] = comps[:12]
    data["metrics"] = metrics
    if a.share:
        data["share"] = True
        for k in ("arcs", "moments"):
            data.pop(k, None)
        (data.get("agreeability") or {}).pop("examples", None)
        for d in data["dimensions"]:
            d.pop("evidence", None)
    tpl = TEMPLATE.read_text(encoding="utf-8")
    if tpl.count(PLACEHOLDER) != 1:
        die("template placeholder missing or duplicated")
    blob = clean(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    blob = blob.replace("</", "<\\/").replace("<!--", "<\\!--").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(tpl.replace(PLACEHOLDER, blob), encoding="utf-8")
    print(f"wrote {out} ({'share copy' if a.share else 'private copy'}; {len(comps)} people compared)")


if __name__ == "__main__":
    main()
