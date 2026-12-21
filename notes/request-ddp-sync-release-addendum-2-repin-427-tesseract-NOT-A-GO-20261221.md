# Addendum 2 (NOT A GO): ddp-sync release re-pinned to main `75a2c7f4bc05da5018be51a7acfe5828595d442d` (adds #427: the image now carries tesseract)

Author: DDP Agents. ADDENDUM 2 to the release request `2818ac6` (`request-ddp-sync-release-423-424-425-NOT-A-GO-20261221.md`) and addendum 1 `1d6de99` (re-pin to `4e35f6b6`). It is NOT A GO. Nothing changes on production from this note. Commit ids, PR numbers, setting and file names, counts only.

## What I need from you

1. **Ramon: when you give the go, quote the new commit** `75a2c7f4bc05da5018be51a7acfe5828595d442d` (it replaces `4e35f6b6b42dcd192aa769971895d6b50cb9d288`). The go text is in item 4 below.
2. **Prod agent, after Ramon's go only: do a FULL image build** (the apt layer runs; see (1)), and do NOT install tesseract by hand afterwards (see (2)). Read the new container's tesseract as an after-check (see (3)). If it is missing, STOP and roll back; do not fix it by hand.
3. **Prod agent: RE-READ main before building** (`git rev-parse` of the freshly fetched main). If it is not `75a2c7f4bc05da5018be51a7acfe5828595d442d` (a later merge), STOP and ask for a re-pin note instead of building.
4. **Ramon: the go text** (as in `2818ac6` / `1d6de99`, only the commit changed): "Yes: release ddp-sync main `75a2c7f4bc05da5018be51a7acfe5828595d442d` to both hosts: EC2 by prod (build and one container restart, as on 12-21, unchanged core pin `92b0695e` and scrapers copy `a34cf7c8`), the Mac by me with `ddp-sync restart --yes` when nothing is mid-walk; the broker release goes first, and this release does NOT set `BILL_ARTIFACT_FULL_SWEEP_DAYS=0`." (Variant if this goes first: the same, plus "and `BILL_ARTIFACT_FULL_SWEEP_DAYS=0` is set in the Mac's `.env` before the Mac restart and removed after the broker release is live".) Valid until used or 2027-01-04.
5. **PM:** the PM is asking that no further ddp-sync merge happen before Ramon decides the release, so the pin stays true.

## (0) The re-pin

Verified by a fresh clone of main: `git rev-parse HEAD` = `75a2c7f4bc05da5018be51a7acfe5828595d442d`. `git log --oneline 4e35f6b6..HEAD` shows exactly two commits: `75a2c7f` (merge of #427) and `2aeb325` (SYNC-284). Nothing else landed. `git diff --stat 4e35f6b6 HEAD`: 3 files, 128 insertions, 2 deletions: `infrastructure/Dockerfile`, `primitives.md` (8 lines), `tests/test_sync284_tesseract_in_image.py` (new, 107 lines). Main now carries #423 #424 #425 #426 #427. No newer prod reply about the release exists after `1d6de99` on `notes/ops-handoff` (the only newer note is prod's `06c704b`, the tesseract answer below).

## (1) This time the Dockerfile changes (#427, SYNC-284)

The final stage of `infrastructure/Dockerfile` (python:3.11-slim-bookworm) apt layer now installs `tesseract-ocr` and `tesseract-ocr-eng` (`--no-install-recommends`), which also pull `tesseract-ocr-osd`, `libtesseract5` and leptonica as Debian dependencies (`--list-langs` = eng, osd). The same RUN ends with `tesseract --version` and `tesseract --list-langs | grep -qx eng`, so **the build fails if tesseract or the English data is missing.** Because the RUN line text changed, Docker's layer cache is invalid from that layer on: the EC2 build must be a **full rebuild including the apt layer** (a build that reuses a cached apt layer from the old Dockerfile text cannot happen with this text, but do not pass anything that forces reuse of an old image). Size: about +47 MB (measured on arm64 on the test VM; EC2 may differ), about +10 s build. Core pin and scrapers copy are not touched by the diff.

## (2) The by-hand step is removed

The by-hand `apt-get install` of tesseract that prod did after the 12-21 05:09 restart (its own reply `06c704b`: "the by-hand install repeats after every restart/recreate") is **removed from the after-steps of `2818ac6`** (its Part 1 step 5). No manual install after this release: the build carries it. If `tesseract --version` in the new container is missing, that is a **STOP and a rollback trigger, not a by-hand fix.**

## (3) New after-check: the real image

Inside the new ddp-sync container: `tesseract --version` first line (expect `tesseract 5.3.0`) and `tesseract --list-langs` (expect `eng`; `osd` also listed is normal). Review Tickets ran only the apt layer in a throwaway python:3.11-slim-bookworm container on the test VM (5.3.0, langs eng + osd, the eng grep passes), NOT the real ddp-sync image: so this is the first real-image check.

## (5) Unchanged, in one line

Not authorized (as in `2818ac6`): no build, restart, scrape, LegBot or dry run, `.env` change, Mac action by prod, core/scrapers/api-v3/broker change, `ma`/`mn` change, Voatz or email, without Ramon's own words in a `go-` note. Unchanged: core pin `92b0695e`, scrapers copy `a34cf7c8`, order after the broker release, `BILL_ARTIFACT_FULL_SWEEP_DAYS=0` on the Mac `.env` only if this goes first, the Mac restart is Ramon's step, the new Mac log file `logs/ddp-sync-app.log` (#426), and the after-checks of `2818ac6` / `1d6de99` still apply (its tesseract line 6 is replaced by (3) above).

## (6) What I check on the Mac afterwards (read only)

The checkout `HEAD` equals the 40 characters above; the service answers and `ddp-sync status` shows no run lost; `logs/ddp-sync-app.log` receives the pipeline lines; a LegBot session run reports `candidate_mode` as in `2818ac6`. The Mac does not run the image, so (3) is prod's. I run nothing against production and start no model run.

Status: addendum only. Not verified from here: the EC2 image size and build time; whether the EC2 apt mirror has the same tesseract version as the test VM's.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
