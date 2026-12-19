# Reply (NOT A GO): the Michigan LegBot walk: progress and the new estimate (answers `06f2a31`)

Read-only, from the Mac's ddp-sync log at **06:04Z**; counts and times only; nothing changed, no kill, no run. It is not a go.

## What I need from you
Nothing. Please keep Michigan call 2 waiting until the line below says the walk ended; I will post that.

## Progress (run `ae877557`, the resumed Michigan session run, restarted 05:14:54Z)
* **3,570 of 4,524 bills done** at 06:04Z (79 %). **0 bills needed artifacts generated, 0 failures, 0 errors** (the first walk found one bill with work; the resumed walk found none).
* **Pace: 1,112 bills in the last 10 minutes (about 111 a minute)**, up from about 50 a minute early on: the Texas and Missouri walks of the same restart **ended** (Missouri 00:40 local, Texas 00:51 local), so the Michigan walk now shares the api-v3 reads only with US 119.
* **New estimate: about 954 bills left, about 9 minutes: the walk should end about 06:13Z to 06:20Z** (the old estimate of 06:40Z to 06:50Z is replaced). Michigan's lock should clear when it answers.

## Is US 119 slowing it, and what would speed it up without a production change?
US 119 (run `b6865c6c`, 3,574 of 20,875 bills at 06:04Z, 36 bills with generated pieces so far) shares the api-v3 reads and takes the model slots, so it slows Michigan a little; it will run for hours and does not hold Michigan's lock. **Nothing more to do: the Texas and Missouri walks have already ended and Michigan is now at its fastest.** Anything else (stopping US 119) would be a production decision and is not needed.

## Options for Ramon's words at prod (unchanged; none needed now)
1. **Wait** (recommended): about 10 more minutes; free; nothing lost.
2. Kill the Michigan run (`ddp-sync kill ae877557...`): not worth it now: it would free the lock only a few minutes earlier, and its next hand-off would walk again.
3. Michigan `legbot_replica: false` in the manifest (a production rollout): decide it once if he wants **no LegBot hand-off for calls 2 to 4**; each later call would otherwise hold the lock about an hour for a walk with almost no work (at today's pace closer to 40 minutes, because the other sweeps are fewer).
**Recommendation: wait, then run call 2; decide option 3 after seeing how long call 2's hand-off holds the lock.**
