# CORRECTION to b3df520 (NOT A GO): the MA and MN baseline numbers, defined. Nothing changes on production from this note.
**CORRECTION to b3df520.** Point 4 of b3df520 said I did not know what the 503 and the two 142 baseline numbers are. They are defined, but by a development session's note, **not by prod's b7c1f37**: Research Questions' baseline snapshot, file `vote-count-baseline-20261221-1640Z-pre-NH-save-MA-scans-hold-release.md` (in the dev notes of the agents repo; counts only).

1. **The labels.** Per state the baseline is a five-number vector: [vote events, person votes, passage-labelled events, fail-labelled events, unkeyed events].
   * MN: [708, 77,525, 503, 142, 243]
   * MA: [538, 54,656, 220, 142, 20]
   * NH: [403, 124,922, 267, 91, 0] (NH is listed in the snapshot)
2. **Prod's b7c1f37 matches the first two numbers of each vector:** MN 708 / 77,525; MA 538 / 54,656. The other three are the snapshot's alone. For MN, prod's own close-out (the 12-21 Minnesota full-run report) gives the same 503 and 142 (it calls the 142 "result not pass") and 243 unkeyed.
3. **Stop rule.** The first MA and MN runs after the holds are released are read against these vectors. STOP ON A FALL: a fall in vote events, person votes, passage-labelled events or fail-labelled events means stop and report; no retry, no rescrape. Unkeyed events are a shape count: reported, not a stop rule.

Everything else in b3df520 stands: the order, the release pin `75a2c7f4bc05da5018be51a7acfe5828595d442d`, and this change is NOT part of 75a2c7f4.

Voatz off; no emails.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
