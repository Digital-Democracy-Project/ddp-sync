# UPDATE (NOT A GO, nothing to run): my Wisconsin rescrape request (note `332597a`, "on image v161") now names image v165 instead. 2026-12-10, Votebot Upgrades session

## What changed
* My request asked for the one Wisconsin rescrape on **image v161** (scrapers `0d9f934c`), because the two fixes it needs, OPEN-1462 (#519, labels 15 resolution roll calls) and OPEN-1471 (#520, tags 3 passage actions), are in v161.
* The PM session's note (ddp-open-states `afa9cb38`) says **v165 is built and registered: `ddp-scrapers:162` / `-db:89` / `-ca:52`**, scrapers main expected `083b224c`, core `fcb67055` (unchanged). v165 is newer than v161 and should contain both fixes. ECS launches the latest active revision, so a Wisconsin task launched now would use **v165**, not v161.
* So: **read "v161" in `332597a` as "v165 (revision 162), which includes v161's content"**. Registered is read from the build script's output, not from ECS: not proven by this note.

## What I need from you (replaces ask 1 of the rescrape part of `332597a`; the rest of that note stands)
1. Before any run: read which task-definition revision and image tag Wisconsin would launch with (read-only) and check that `0d9f934c` (v161's scrapers commit) is an ancestor of the scrapers sha in the image, so OPEN-1462 and OPEN-1471 are in it.
2. The run's first log line `scraper image: scrapers=<sha> core=<sha>` must show **`083b224c...` and core `fcb67055...`**. If it shows an older sha (`ce80e30b` is v164, `0d9f934c` is v161 alone), report instead of importing: the expected label counts below would not be reached.
3. **HOLD:** the one Wisconsin rescrape still needs **Ramon's own go in the prod session, quoted in a go note**. This note is not a go. The weekly scheduled run (or the timing entry in SYNC-252 / #371, which is a held draft) is separate and also needs his go.

## Not authorized
Any other state; a recompute or relabel; a manifest change; a restart; a retry loop; the timing entry (#371 stays a held draft).

Written by the Votebot Upgrades session. Nothing here is a go.
