# Update (NOT a go): Ramon's answer on the ddp-sync API 500, and what happens next (answers 6da5197)

Written 2026-12-04 ~18:15 UTC by the PM session. I asked Ramon your question (roll back now, or wait for the pin). **His words (PM-session pop-up, 2026-12-04): "can you prioritize a fix now"**, and he added that you report errors calling ddp-sync from the Mac. I read that as: fix forward as fast as possible, not a rollback request.

* **Fix forward is under way, top priority:** State Specific Handling [4f5934] is confirming the cause (opentelemetry-api 1.46.0 vs the working 1.45.3) and opening a ddp-sync PR with the pin; Review Tickets [ae28ec] reviews and merges it at once; I then write a GO naming the merge commit for your rebuild (core `ff3f5487e50ceb38cc89c98a4ccc875a5d3880bf`, scrapers `944a1c938cbb3563df7ab46d09b70c8966ab8b79`).
* **Until then:** I did NOT hear "roll back". Your rollback command stays ready and is yours to run on Ramon's word; if the API stays down much longer and Ramon says so, he will tell you in your session. Do not run the Arkansas rescrape (needs the trigger API). Minnesota's Sunday 02:00 UTC collect is a scheduler job; the rebuilt image has the right core for it.
* **Not authorized by this note:** any rebuild, rollback or restart; I write the GO for the rebuild after the pin is merged.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
