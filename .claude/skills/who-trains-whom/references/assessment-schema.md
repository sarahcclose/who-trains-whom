# out/assessment.json

`build_board.py` renders this together with `out/metrics.json` (the counts are merged in
automatically; don't copy them). Required: `name`, `headline`, `dimensions`. Empty sections
are hidden.

```json
{
  "name": "Sarah",
  "year": 2026,
  "title": "Sarah's year with Claude",
  "headline": "One sentence. Funny, true, specific.",
  "ledger_verdict": "One line on what the ledger says.",
  "dimensions": [
    {"id": "two-way", "group": "partnership", "name": "Two-way street", "score": 8,
     "verdict": "one line", "evidence": ["measured: …", "digest: …", "inferred: …"]}
  ],
  "agreeability": {
    "earned": 30, "caved": 12, "held": 6, "skipped": 4,
    "verdict": "one line",
    "examples": [{"verdict": "earned", "you": "short quote", "claude": "short quote", "why": "what changed"}]
  },
  "temper_verdict": "one line, mention the after-compaction number",
  "isms_verdict": "one line",
  "arcs": [{"title": "", "started_as": "", "ended_as": "", "who_moved_it": "You | Claude | Both", "turning_point": ""}],
  "moments": [{"date": "2026-04-29", "tier": "raised", "quote": "short, no names"}],
  "awards": [{"title": "Most-said Claude-ism", "detail": "\"You're right\": 181 times"}],
  "moves": ["three moves for next year"],
  "caveats": ["coverage gaps, what wasn't measured"]
}
```

`examples[].verdict` is one of `earned`, `caved`, `held`. Scores are 0-10 or `null`.
`--share` removes `arcs`, `moments`, `agreeability.examples` and every `evidence` list.
