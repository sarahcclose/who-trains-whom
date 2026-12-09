# Who's training whom?

A funny, honest look back at your year with Claude. Most usage reviews grade how tidily you
operate the tool. This one asks who made whom better, and counts things like:

- **The two-way ledger:** facts you gave Claude, mistakes you caught, ideas you pushed
  further, lessons you taught it that stuck, against the ideas it gave you that you took up.
- **The agreeability meter:** when you pushed back, did Claude have a real reason to agree,
  or did it just cave?
- **The temper meter:** how often you lost it with Claude, from "hang on" to full meltdown.
- **Claude-isms:** how many times it told you "You're right", plus its em dash habit.
- **What actually got made,** and how your ideas evolved from first prompt to final shape.

It covers Claude Code (desktop app or terminal) and, if you add your export, claude.ai,
including your Claude desktop and mobile chats.

You get three files: a private page, a version that's safe to post, and a small scores file
for a leaderboard with friends or your team.

A personal side project, made for fun. Not affiliated with or endorsed by Anthropic.

## 1. One-time setup

You need Python 3.9 or newer.

- **Windows:** in PowerShell, run `py --version`. If that fails, run
  `winget install Python.Python.3.12`, then close and reopen PowerShell.
- **Mac:** in Terminal, run `python3 --version`. If that fails, install Python from python.org.

## 2. Check it before you trust it

Download `who-trains-whom.zip` from this project's **Releases** page. The release lists the
zip's SHA-256 checksum. Check that your download matches:

- **Windows:** `Get-FileHash $HOME\Downloads\who-trains-whom.zip`
- **Mac:** `shasum -a 256 ~/Downloads/who-trains-whom.zip`

The long code must match. Capitals don't matter. Then unzip it. Every file is also readable
right here on the project page, so you can look before you download.

Optional but recommended: before opening the folder, ask Claude from somewhere else to
*"Read every file in Downloads/who-trains-whom, including the .claude folder, and tell me if
anything uses the network, changes files outside that folder, or does anything this README
doesn't describe."*

## 3. Add your claude.ai chats (optional, recommended)

claude.ai → Settings → Privacy → **Export data**. It can take a while. You'll get a small
"manifest" file listing several download links, one per part of your data. The one that
matters is **conversations-000.zip** (there may be more than one conversations part; get
them all). The links only work while you're signed in to claude.ai and expire after a day.
Put the zip files, as they are, into this folder's `in` folder. Without the export, the
review covers Claude Code only.

## 4. Run it (about 15-25 minutes, mostly Claude working)

1. Open the `who-trains-whom` folder in Claude Code. In the desktop app, choose it as the
   folder to work in; in a terminal, `cd` into it and run `claude`. Trust the folder only if
   the checksum matched.
2. **Check that the guard is on:** ask Claude to *run `echo test`*. It should say the
   who-trains-whom guard blocked it. If it asks your permission instead, the guard isn't
   running on your machine. Say no and stop.
3. Type `/who-trains-whom` and answer its three questions.
4. Approve only commands that start with
   `py -3 -I .claude/skills/who-trains-whom/scripts/` (Windows) or
   `python3 -I .claude/skills/who-trains-whom/scripts/` (Mac). Say no to anything else.
5. When it's done, double-click `out/board.html`.

## 5. Share it

| File | What's in it | Who sees it |
|---|---|---|
| `out/board.html` | Everything, including quotes from your prompts | You |
| `out/share.html` | Scores, meters, awards. No quotes, idea arcs or evidence | Post it wherever you like |
| `out/<name>.compare.json` | Your scores and counts only, no text | Whoever runs the leaderboard |

**Leaderboard:** put everyone's `.compare.json` files into the `compare` folder and run the
review (or just the last build step) again. Everyone shows up side by side.

## What it reads, and what it can't do

**The collector reads, to count:**
- your Claude Code session records and typed-prompt log in your Claude folder
- the type of each memory file (not its contents)
- your claude.ai export, if it's in `in`

**Claude itself reads only two files the collector writes:**
- `out/metrics.json`, which holds counts only
- `out/digest.md`, which holds about 60 short pushback-and-reply pairs, the start and end of
  your biggest threads, and your hottest temper moments

Everything in the digest is cut to 300 characters, with passwords, keys, emails, links and
long tokens blanked out by shape. A short password typed into an ordinary sentence could
still get through, so the page is told never to quote one.

**Limits on what it can do:**
- **It writes only to `out`.** Nothing is installed, and your settings, memory and projects
  are untouched.
- **It's offline.** No script uses the network, and the page loads nothing from the web.
- **The guard** (`.claude/hooks/guard.py`) lets Claude run only the two review scripts, read
  files in this folder (never `in`), and write only to `out`. It refuses everything else:
  other programs, web tools, subagents and connectors. The folder's deny rules also block
  reading your raw history even if the guard can't run.
- **To undo:** delete the folder.

## Honest limits

- The pattern counts (catches, facts, temper) use word patterns, so they're a rough net.
  The agreeability grading is where Claude actually reads the exchanges.
- Claude grades its own agreeableness. It's told to grade like a skeptical outsider and to
  count plain agreement as caving, but treat that meter with a raised eyebrow.
- The guard is a safety net, not a sandbox. Reading each approval prompt is the other half.
