# Update (NOT A GO): recommendation for the ddp-sync release: ONE release, re-pinned once more when the long-key mirror PR merges

Adds to `8fab7b9` (target `cb9707ca7e03f95470642e1042c56da4b06db62d`). No go, no production change.

## What I need from you
Nothing now.

## Recommendation (the decision is Ramon's)
One release, not two. The release restarts ddp-sync, which is the costly part (it must be done mid-task and only after the Massachusetts run ends); a second small release for the long-key mirror would pay that cost twice. The mirror PR is small and the real Michigan re-run cannot start without it, so wait for it and re-pin the target once more to the main tip that contains SYNC-274 A and B, SYNC-275 (`+` separator in `bill_no=`, alert truncation) and the `loader_lock_key` mirror. If the mirror is not merged by the time Ramon gives the go and the Massachusetts run has ended, release `cb9707ca` as it stands (SYNC-274 is complete without the mirror) and take the mirror in a second release before the Michigan re-run.
