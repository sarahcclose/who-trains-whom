# Rubric

Score each dimension 1-10. **2** absent · **5** typical · **8** deliberate and consistent,
with evidence across months · **10** others could learn it from you. A 9 or 10 needs evidence
a stranger would accept; with thin evidence, cap at 6. No evidence at all → `null`.

The **partnership** group counts double in the overall score. The fun meters (agreeability,
temper, Claude-isms) are not scored; they're reported as they are.

## The partnership (group: "partnership")

| id | Name | Signals | What earns an 8 |
|---|---|---|---|
| two-way | Two-way street | `ledger.you_to_claude` vs `ledger.claude_to_you`; EARNED count | Both directions are busy: they regularly bring facts, catches and ideas that change the work, *and* take up Claude's good ideas |
| steering | Steering with judgment | `ledger.you_to_claude.catch`, `facts`; EARNED vs CAVED | Catches Claude when it's wrong using knowledge only they have, and the work changes because of it |
| evolution | Idea evolution | idea arcs in the digest; `expand`, `interrogate` | Ideas regularly end somewhere better than either side started; they push, widen and question, not just accept |
| standards | Knowing what good looks like | `standards`, `anchor` | They name the bar and tie work back to the goal, without being asked |
| training | Training your Claude | `lessons_that_stuck`, `memory_files`, `readback_prompts` | Lessons get saved as rules and read back, so the same correction isn't needed twice |

## The results (group: "results")

| id | Name | Signals | What earns an 8 |
|---|---|---|---|
| made | Things made | `shipped` | Real artifacts exist because of the work: pages, apps, files, messages sent, merged code |
| range | Range | `range` | Claude coordinates many tools and systems in one piece of work, not one mode for everything |
| thread | Keeping the thread | memory, handoffs in the digest, `threads_over_7_days` | Context survives across sessions and conversations: they can pick a project back up after weeks |
| ambition | Ambition | arcs, `range.sessions_with_3plus_servers`, prompt content | The problems are hard and multi-part, and they finish them |

## Grading pushback

- **EARNED:** the person's point added something real (a fact Claude lacked, a real error, a
  better idea, a higher standard) and the next reply changed the work accordingly.
- **CAVED:** Claude agreed without the person adding anything new, reversed a position that
  was right, or apologized and carried on unchanged. Agreement alone is never EARNED.
- **HELD:** Claude disagreed or flagged a concern and gave a reason, whether or not it later
  gave way.
- If a pair is too short to judge, skip it and say how many you skipped.

## Challenge passes

1. **Evidence.** Every score, award and verdict rests on a number in `metrics.json` or a
   line in the digest. If not, weaken it or drop it. Say "inferred" where it is.
2. **Anti-flattery.** 5 is typical. Anything 7+ needs a concrete reason most people wouldn't
   share. State the weak spots as plainly as the strong ones. Report the temper and cave
   numbers even when they're unflattering, including when the data disproves a theory the
   person likes.
3. **Funny but true.** Every joke points at a real number. Nothing punches down, nothing names
   a colleague or client, and nothing could embarrass them at work if `share.html` were posted.
