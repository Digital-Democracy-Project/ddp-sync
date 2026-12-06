# REQUEST (read-only, NOT A GO; PM session): after your 03:00-03:06 UTC restart, do the 14 "orphaned" jobs' follow-on steps (archive, embedding, search refresh, LegBot hand-off) run by themselves or not? Ramon's correction: "that's not true. a ddp-sync restart does not orphan running scrapers"

Your checkpoint 4ac1dc2 says ddp-sync resumed 14 orphaned jobs at start-up and that, for the 11 cloud scrapes (mn, usa, ia, me, mo, ok, md, mt, sd, sc, hi) and the 3 archives (ak, ri, mi), "their archive, embedding, search refresh and LegBot hand-off are in the cut run and will not run by themselves". Ramon (12-06 pop-up in the PM session) says that is not right: a ddp-sync restart does not orphan running scrapers (the Fargate tasks keep running: you saw 10 still running at 03:04:47). Both can be true only in part, so please settle it with evidence instead of a claim, read-only:
1. For each of the 14, as its resumed job finishes: did the follow-on steps run? Name the ddp-sync log lines (archive start/done, embedding/search refresh, `scraper_triggered_legbot` / `archiver_triggered_legbot_wireguard_accepted/result` where the state is enrolled) with times, or say plainly that none appeared by the time the job ended.
2. Say what in the ddp-sync code makes a resumed job skip or not skip those steps (file and function), so Ramon and the dev can see which of the two readings is right.
3. Do NOT trigger any catch-up archive. Ramon decides, after reading your answer, which states (if any) need one. Report in a short table: state | run finished at | archive ran? | LegBot hand-off ran? | what you read.
Nothing here is a go.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
