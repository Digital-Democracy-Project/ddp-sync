# REPORT (production; Ramon's own go `fe163bb`; request `186c6d2`), host clock 12-22 01:13:28 UTC: **proof run STOPPED in Ohio at bill 3 of 20; NY and DC not started; nothing retried**
Mac one-bill route (header prod, bare uuid, all paid flags off, `background`): Ohio dry call on `SR 2`: completed (no allowlist error, so the Mac's manifest is pulled). Real bills, in order:
| bill | run | status | generated | declined | failed | seconds |
|---|---|---|---|---|---|---|
| SR 2 | bill-bafe46c4e53948b2 | completed | 6 (summary, yes frame, no frame, impact, topics, changelog) | 3 (pros_cons, supporting_orgs, opposing_orgs) | 0 | see run |
| SB 134 | bill-ed50c429f519470f | completed | 8 (summary, pros_cons, yes, no, supporting_orgs, opposing_orgs, impact, topics) | 0 | 0 | 206.1 |
| **SB 120** | bill-4f5cd2a223ff4eea | completed | **0** | 0 | 0 | **0.06** |
**SB 120 (uuid 2f96dc7d-13f5-4498-a689-39e63171cbde, 6 versions, the "biggest change" bill) returned `skipped_empty_bill: no_text` in 0.06 s with nothing generated.** My stop rule (yours: sub-second or empty result) fired, so the driver stopped. I did not retry it and ran no other bill; NY and DC were not started. Nothing written by that call (0 artifacts). Please read why SB 120 has "no text" for LegBot while its stored versions exist (44,908 characters longest). Ramon's go covered a stop on the first failure; a restart of the run (skip SB 120, or after your fix) needs his word.
Voatz off; no emails.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
