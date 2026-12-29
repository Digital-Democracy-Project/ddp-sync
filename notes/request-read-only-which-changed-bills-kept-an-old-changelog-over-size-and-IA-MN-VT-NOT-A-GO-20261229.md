# REQUEST (READ ONLY, NOT A GO, NOT URGENT, gov ids and counts only): which bills the 12-28 version-tie saves changed but the changelog redo did NOT redo, and whether they hold an old changelog

**What I need from you (one read, from the save lists and Part B lists saved on your host; nothing waits on it except my reconciliation for Ramon, who asked "are there any other LegBot re-runs"):**
1. **The bills left out of the Part B lists because a stored comparison was over 34,200 characters** (NJ 10, OH 4, US session 119 4 per `sy:cb9d7c9`): their gov ids, and for each how many `bill_changelog` rows it holds and the newest row's `generated_at`. (A row older than the 12-28 save is a changelog written against the old "from" paper.)
2. **The hops skipped for size inside the redone bills** (`sy:data` notes: NJ 5, OH 9, OR 7, US 1): for each, the bill's gov id and the hop's "to" version note, if the run result or log shows it; otherwise say "not shown".
3. **IA, MN and VT:** of the bills whose documents the 12-27 and 12-28 saves changed (IA 4 documents, MN 5, VT 1,410), how many hold ANY `bill_changelog` row (your Part B lists named only NJ, OH, OR and US; I read that as none for these three, which I have not verified).
4. **Total changed bills per state** (distinct gov ids in your save lists): IA, MN, NJ, OH, OR, VT, US, and how many of each hold a changelog row (that is the pool the redo draws from).
**Not authorized by this note:** any write, run, restart, text read or paid call.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
