---
name: who-trains-whom
description: >-
  "Who's training whom?" A funny, honest year-in-review of how this person works with
  Claude across Claude Code and claude.ai: a two-way ledger of who improved whom, an
  agreeability meter, a temper meter and a Claude-isms count, scored on a fixed rubric so
  people can compare. Read-only and offline; writes only to out/. Use when the user types
  /who-trains-whom or asks for their who's-training-whom review.
compatibility: Claude Code (desktop app or terminal) on Windows, macOS or Linux; Python 3.9+ (standard library only).
metadata:
  version: "1.0.0"
---

# Who's training whom?

Most usage reviews grade how tidily someone operates Claude. This one asks a different
question: across the year, who made whom better? It reads the person's own prompts, how
Claude replied when they pushed back, and what got made, and turns that into a page that is
honest enough to learn from and funny enough to share.

## Ground rules (a guard hook in this folder also enforces them)

- **Read-only, offline, inside this folder.** Write only under `out/`.
- **Read only `out/metrics.json` and `out/digest.md`.** Never open raw history, transcripts or
  the export in `in/`. The guard blocks it; don't work around a block, tell the person.
- **Secrets:** never write one or guess at a redaction mark.
- **Names:** no client, company or colleague names on the page. Quotes in the temper hall and
  examples keep only the heated or telling part; cut names out.
- **Tone:** funny, warm and candid. A 5 is typical, and saying so is fine. The jokes land
  because the numbers are real.

## Steps

1. **Ask once, in one message:** their first name; the year (default this year); whether they
   added a claude.ai export to `in/`. The export also covers Claude desktop and mobile chats
   (claude.ai → Settings → Privacy → Export data; it arrives as a list of download links, and
   the conversations zip files are the ones to put into `in/`). If it
   isn't there yet, say the review will cover Claude Code only, and offer to wait.

2. **Measure.** Say what it does, then run exactly this (`PY` = `py -3` on Windows,
   `python3` on macOS/Linux; forward slashes; nothing else on the line):
   ```
   PY -I .claude/skills/who-trains-whom/scripts/collect.py --out out/metrics.json --digest out/digest.md --year <Y> in
   ```
   Read the `coverage:` line aloud in plain words.

3. **Read** `out/metrics.json` and `out/digest.md`.

4. **Grade the pushback pairs** in the digest, one by one: EARNED, CAVED or HELD (definitions
   in `references/rubric.md`). You are grading Claude, so grade like a skeptical outsider: if
   Claude agreed and you can't say what new information or better idea the person brought,
   it's CAVED. Count the results.

5. **Score** the nine dimensions in `references/rubric.md` with their exact ids. No evidence
   means `null`, never a default 5. Then write `out/assessment.json` in the shape given in
   `references/assessment-schema.md`, including:
   - 3-5 idea arcs from the digest: what it started as, what it ended as, who moved it
   - up to 6 temper moments (short, no names) and 3-6 graded pushback examples
   - 4-6 awards: superlatives backed by a real number ("Most-said Claude-ism", "Biggest catch")
   - three moves for next year that fit how this person actually works

6. **Challenge it** with the three passes in `references/rubric.md` (evidence, anti-flattery,
   funny-but-true). Fix what they find and rewrite `out/assessment.json`.

7. **Build** (three commands, one at a time):
   ```
   PY -I .claude/skills/who-trains-whom/scripts/build_board.py out/assessment.json --metrics out/metrics.json --compare compare --out out/board.html
   PY -I .claude/skills/who-trains-whom/scripts/build_board.py out/assessment.json --metrics out/metrics.json --share --out out/share.html
   PY -I .claude/skills/who-trains-whom/scripts/build_board.py out/assessment.json --metrics out/metrics.json --export-compare out/<name>.compare.json
   ```

8. **Finish** in a short message: open `out/board.html` (double-click it); the headline; the
   ledger ratio; their cave and temper numbers; and what each file is for:
   - `board.html` is private (it has quotes)
   - `share.html` is safe to post (no quotes, arcs or evidence)
   - `<name>.compare.json` goes to whoever keeps the leaderboard; it holds scores and counts only

   Say that nothing outside this folder was changed.
