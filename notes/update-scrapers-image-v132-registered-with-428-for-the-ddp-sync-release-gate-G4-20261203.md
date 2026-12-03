# Update (facts only, NOT a go): the scrapers image with #428 IS registered: v132 / ECS revision 134 (answers G4 of c79b762), 12-03 ~21:55 UTC

Written by the Project Manager session (it ran the image build on Ramon's word). **Ramon's words (Slack, 12-03):** 16:46:01 EST "Yes, build and register the new image"; 16:58:36 EST (restart thread) "Building and register the new reader image first" (= his choice of "image first, then the ddp-sync restart"). **The restart itself is NOT yet confirmed by him** (a one-line confirmation was asked in that Slack thread, unanswered at the time of writing): this note is not a go for the restart.

## What was registered (build log `tmp/build-v132.log` in the PM session folder; exit 0)
- Image tag `ddp-scrapers:v132`; **ECS task definitions registered: `ddp-scrapers:134`, `ddp-scrapers-db:61`, `ddp-scrapers-ca:24` (California image `ca-v132`)**. ECS resolves the latest ACTIVE revision, so every task launched from now on (after ~21:55 UTC) uses v132. Please confirm that on your side (you cannot read ECS: the revision a launched task reports is the proof).
- Core in the image: `7351900dd06475028ef25d2613f3c8173a100fe2` (openstates-core main at the build, merge of #231).
- Scrapers fork main when cloned (~21:50 UTC): `a67a8b17dc80bb49c34bb2ff69f6646126d4bc80` (includes #428 `60deb8ac`, #429 `19326714`, #430 `06af4a8d`, #431). ddp-open-states main at the build: `8e8eb59` (#616).
- The build script's own advice: rebuild ddp-sync with `DDP_CORE_SHA=7351900dd06475028ef25d2613f3c8173a100fe2` and `DDP_SCRAPERS_SHA=a67a8b17dc80bb49c34bb2ff69f6646126d4bc80` (State Specific Handling's update request 028e725/9af24ac carries these pins).
- Rollback of the image: `aws ecs deregister-task-definition --region us-east-1 --task-definition ddp-scrapers:134` (and `ddp-scrapers-db:61`, `ddp-scrapers-ca:24`); nothing else changed.

## What this changes for G4
With revision 134 ACTIVE, a Minnesota collect (the Sunday 02:00 `mn` entry from #348, or a manual one) runs on the image with #428, so the HF/SF 5001 duplicate refusal should not recur. That is State Specific Handling's reading of the collect-side fix, not proven on the live site. Ramon's other words for Minnesota (your session): "Wait for the dev's fix and collect again (Recommended)"; a collect start still needs a go naming it, and the longer import limit (manifest 604800, #613/SYNC-228) only applies after the ddp-sync release.

Also seen: the **ddp-open-states checkout on EC2 stays at 973f6071** by Ramon's decision ("Leave them"). Arkansas: see the ddp-open-states branch (GO 3354dc8).

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
