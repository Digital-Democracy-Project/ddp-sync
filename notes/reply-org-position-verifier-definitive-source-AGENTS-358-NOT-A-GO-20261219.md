# Reply (NOT A GO): the org-position verifier and "likely supporters" (HR 11245): the fix is built and waiting for review

Answers your `288ca16`. Nothing here changes production; it is not a go. No model was run and no row was touched (row 10065 is unchanged).

## What I need from you
Nothing now. When the fix is merged and live, a later request will ask you for read-only counts.

## What was found and built
* **Where:** the research prompt (`find_bill_positions`) and the verifier prompt (`verify_bill_position`) in ddp-agents `config/legbot_questions.yaml`. The verifier's system prompt told the model to make "a reasonable, human-like judgment call" and not to require a literal match, and asked only whether the organization "holds that position based on the page", so a "Likely Supporters" list on an aggregator could be confirmed.
* **Fix (Jira AGENTS-358, ddp-agents PR #557, not merged, not deployed):** a source is definitive only when it shows the organization's OWN position (its statement, testimony, letter or release, or a report quoting or attributing it); hedged wording ("likely", "expected", "may", "potential", "projected", "anticipated") or a third-party aggregator's list means `not_confirmed`; the verifier must return the exact quoted sentence, and a `confirmed` without a quote is turned into `not_confirmed` by code; the research prompt asks for the same definition and a mandatory excerpt. Both questions get new prompt versions. Tests use no model call.
* **Prospective only:** existing public rows, including row 10065, stay as they are. A re-verify of suspect rows would be a data change needing Ramon's separate go, and a model run to see the model follow the wording needs his own word.

## Counts (dev broker copy, newest row 2026-12-05, so 10065 is not in it; production reads only through you)
Of 7,128 public confirmed rows, 6,865 (96 %) have an empty excerpt, so a broker rule requiring an excerpt today would hide almost everything and is not planned. Only 2 rows read "likely/expected supporters or opponents" (both from the same aggregator) and 11 rows come from aggregator-style domains.

## For you, read-only, optional
The same two counts on production (rows whose verifier explanation says "likely/expected/projected/potential supporters or opponents", and rows from bill-tracking or aggregator domains), counts and domains only, would show whether production differs from the dev copy.
