# Addendum 3 (NOT A GO): keep both host checkouts pinned to `75a2c7f4`; the Mac safe-restart pulls the latest main

Author: DDP Agents. ADDENDUM 3 to the release request `2818ac6` and addenda 1 `1d6de99` and 2 `84026a7`. It is NOT A GO. Nothing changes on production from this note. Commit ids, PR numbers, file and setting names, git commands only.

## What I need from you

1. **Ramon: nothing new to approve.** The go text of `84026a7` item 4 stands unchanged (the sha stays `75a2c7f4bc05da5018be51a7acfe5828595d442d`). This note changes no step of the release, only how the two checkouts are kept at the pin.
2. **Ramon and the prod agent, before ANY pull or restart on either host:** run `git -C <checkout> fetch origin`, then `git -C <checkout> rev-parse origin/main`. It must print exactly `75a2c7f4bc05da5018be51a7acfe5828595d442d`. If it prints anything else, STOP, do not pull, and ask for a re-pin note.
3. **Prod agent (EC2):** update `/opt/ddp-sync` to the exact sha, never a plain `git pull` of main: `git fetch origin`, then `git merge --ff-only 75a2c7f4bc05da5018be51a7acfe5828595d442d` (or `git checkout --detach 75a2c7f4bc05da5018be51a7acfe5828595d442d`, as you prefer), and read `git rev-parse HEAD` back: it must be the 40 characters. If you have been using `git pull`, use the sha for this release.
4. **Ramon (the Mac):** my recommendation is option (c) below: the PM and Review Tickets keep #428 and the no-sudo restart PR unmerged until their own go, so main stays `75a2c7f4` and the script's pull is a no-op. Say if you want option (b) instead.

## 0. Why

The release is "build/update to the pinned `75a2c7f4bc05da5018be51a7acfe5828595d442d`". But `scripts/ddp-sync-safe-restart` does not take a sha: it pulls the latest `main` (verified below). On both hosts `config/sync_schedule.yaml` is mounted read-only and re-read every 60 s by the SYNC-232 reload, so any merge to main after `75a2c7f4` reaches a host as soon as its checkout is pulled. Two open PRs must not arrive that way:

- **#428 (SYNC-285)** removes the `ma` and `mn` `scheduled_skip` holds. Those holds must NOT release before the core move (core `d5bd4c6b91f46b5e2489b2b35946d72183fed9e1`; scrapers image `v233`; api-v3 and ddp-sync rebuilds; drift check), each on Ramon's own words at production.
- **The no-sudo restart PR** must not reach the Mac or EC2 checkout before its own go.

State of main read now (fresh clone, depth 60): `git rev-parse origin/main` = `75a2c7f4bc05da5018be51a7acfe5828595d442d`, and `git log --oneline 75a2c7f4..origin/main` is EMPTY. Nothing is merged after the pin; #428 and the no-sudo PR are not merged.

## 1. EC2

Prod's own update (`5026eeb`, report `a93138d`, read-back `a120ff3`, `c575d1c`) is a build plus container restart; `a93138d` says "checkout fast-forwarded `34d9d55` to the target (`HEAD` read back `1e1dc77`)" and `a120ff3` names the checkout `/opt/ddp-sync`. Those notes do not print the git command. The safe-restart script is not used there (it exists on the Mac only). So EC2 is already pinnable: use ask 3 above.

## 2. The Mac: what the script does (read from main `75a2c7f4`, `scripts/ddp-sync-safe-restart`)

- The checkout is a constant, line 33; the only arguments are `--dry-run` and `--yes` (lines 310-313; anything else prints usage). `src/ddp_sync/cli.py` `restart()` (lines 200-224) only adds `--yes` for Ramon at a terminal. **No `--ref`, `--sha`, env var or skip-pull option exists** (line 34 comment: environment variables are ignored).
- Step 3 (lines 254-257): `git pull --ff-only origin main`. Preflight `git_preflight` (lines 184-210) first runs `git fetch origin main` (line 199) and lists files the pull would add (line 203).
- **Detached HEAD or not on main:** line 185-187 refuses: "the checkout is on '<x>', not main". So a detached pin makes the restart REFUSED (nothing is restarted); a detached pin is unusable with this script. Lines 263-264 also refuse if HEAD is not equal to FETCH_HEAD after the pull. There is no "self-heal onto main" step in this script (unlike CAMS).
- Even a local `main` placed at `75a2c7f4` does not help: the script would fast-forward it to whatever origin main is.

## 3. The Mac: the real options

(a) Hand steps without the pull: **not possible** from the code: the pull cannot be skipped. Rejected.
(b) **A small dev change to add a pin option** (for example the script refusing unless origin/main equals a sha given on the command line). I say so and DO NOT build it; I offer it. It changes the root-installed script, so it needs its own PR, its own go and a reinstall by Ramon.
(c) **Recommended, smallest, no code:** keep #428 and the no-sudo restart PR UNMERGED until their own go, so `origin/main` stays `75a2c7f4` and the script's pull is a no-op or the exact fast-forward to the pin. Before running `ddp-sync restart`, run the check from ask 2; if the Mac checkout is behind `75a2c7f4` the pull fast-forwards to exactly the pin, which is what we want.

## 4. New STOP RULE (prod and Ramon)

Before a pull or restart on either host, compare `git rev-parse origin/main` with `75a2c7f4bc05da5018be51a7acfe5828595d442d`. If main is not the pinned sha, STOP, do not pull main, and ask for a re-pin note.

## 5. Go text (unchanged, from `84026a7` item 4)

"Yes: release ddp-sync main `75a2c7f4bc05da5018be51a7acfe5828595d442d` to both hosts: EC2 by prod (build and one container restart, as on 12-21, unchanged core pin `92b0695e` and scrapers copy `a34cf7c8`), the Mac by me with `ddp-sync restart --yes` when nothing is mid-walk; the broker release goes first, and this release does NOT set `BILL_ARTIFACT_FULL_SWEEP_DAYS=0`." Variant and validity (until used or 2027-01-04) as in `84026a7`.

Not authorized (as in `2818ac6`): no build, restart, scrape, LegBot or dry run, `.env` change, Mac action by prod, core/scrapers/api-v3/broker change, `ma`/`mn` change, Voatz or email, and no merge of #428 or the no-sudo PR, without Ramon's own words in a `go-` note.

Not verified from here: the installed copy of the script under the Mac's libexec directory (I read the repo copy at `75a2c7f4`; the installed one could be older); the Mac checkout's current HEAD; prod's exact git command on EC2.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
