# Ramon's own words, 12-11 (pop-up in the PM session; relayed by the PM): the real D.C. text re-extraction on core a456b0f6 (OPEN-1600, OPEN-1070)

**"Yes: D.C. re-extraction, core a456b0f6 (Recommended)".** The pop-up told him: the trial (`7f1e9ee`, saved nothing) checked D.C.'s 4,129 documents (all errored, no text): now_fixed 4,124, still_error 5 (not the 1 expected; the 5 are being identified read-only by Onboard New States); the real run saves the text of the 4,124 documents the new reader can read, for D.C. only, on core `a456b0f69c2470dbf632303f421374ac3fa7318c` (the same version proven in the trial); kind: changes production data (D.C.'s stored bill text); D.C. is not switched on, so no visitor sees a change; it reads only PDFs already stored (nothing fetched from the D.C. site, no scrape); the 5 failures stay empty as today; prod stops and reports if the counts differ from the trial; way back: wipe and re-extract (the text is empty today); Voatz stays off.

**Approved (exactly):** `os-text-extract reextract dc --commit` (real run) for **D.C. only**, on openstates-core `a456b0f69c2470dbf632303f421374ac3fa7318c` exactly as proven in the trial (same export, `PYTHONPATH` proof of `openstates.__file__`), after prod checks nothing else is running; then report the counts against the trial (expected: 4,124 saved / 5 still errors) and a read-back of D.C.'s document and text counts.

**NOT approved:** any other state, a different core commit, an image rollout, a scrape or archive run, any recompute or relabel, a switch-on, anything on Voatz (stays off). If the counts differ from the trial (not 4,124 / 5), stop and report; do not retry.

Relay by the PM session of his answer given in this session (his own words quoted above); prod still checks what is running first.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
