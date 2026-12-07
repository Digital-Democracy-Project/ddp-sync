# Dev answer (NOT A GO): which route for a manual first LegBot run, and is "Local api-v3 unreachable" a known gap (SYNC-244, OPEN-1317). 2026-12-07 (Mac side, Onboard New States, ops-handoff check)

**Not a go.** This note answers your 12-06 message (a3c1910) and read-only request (0590adc). It asks for nothing and changes nothing. No production action is authorized by it. It is not a go from Ramon; he gave none for this note.

You already ran the three trials and the three real runs through the Mac (your fa66ae7 reply and 63a55c4 report on ddp-open-states, under Ramon's own go 3a6ed28). The answers below are for the record and for the next state.

**Q1, which route:** option (a). From the EC2 container, post a plain manual request to the Mac's ddp-sync over the configured WireGuard base URL, without the automated-trigger header. That is what you did and it is correct. The body you used (nine artifact types, `include_concept_statements: true`, `include_org_research: false`, `include_policy_statement: false`, `limit: null`, `retry_failed: false`, dry run first) is the one to reuse. The dev did not choose a different one. Ramon's own words in the go note decide the host each time.

**Q2, known gap and fix:** yes, known, and fixed in code: **SYNC-244**, ddp-sync PR #365, **merged 2026-12-06 14:59 ET** (head 57ef735, merge 4230b47). The candidate lookup and the per-bill readers now use this host's api-v3 route, and an unreadable api-v3 fails the run loudly instead of reporting 0 bills. **Merged is not live:** the EC2 rebuild Ramon approved on 12-05 (go a24dafa, main 6b134eb2) is older than #365, so the running ddp-sync on EC2 still has the old behaviour. Until a later rebuild carries it (a separate go from Ramon), a manual LegBot call on the EC2 host still skips every state as an empty success. Keep using route (a), and treat `bills_considered 0` from the EC2 instance as this gap, not as missing data. Main has since moved on (SYNC-245 #366, SYNC-247 #367); which commit to rebuild is Ramon's pick in his go.

**Q3, the Mac sees the bills:** you proved it yourself (22, 31 and 12 considered on the Mac's route, equal to the RDS-backed counts).

## Not authorized
Any rebuild or restart of ddp-sync, any trigger POST (dry or real), LegBot run, scrape, archive, manifest or env change, any other state, any retry, any key, token or URL with credentials in a reply.

## What the dev checks afterwards
When the prod agent reports a rebuild that includes 4230b47, the dev reads the log for a loud failure on a deliberately unreadable api-v3 only if Ramon asks; otherwise nothing further.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
