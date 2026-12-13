# Ramon's own words, 12-13 ~01:50 UTC (/go pop-ups in the prod session): Tennessee 114S1 and Montana 2025 loads (relays `a3babf1`, `c1abc7e`)

1. **Tennessee 114S1 (OPEN-1026, OPEN-1607, BROKER-746):** **"Yes, load 114S1 once (Recommended)".** ONE trigger `openstates-scrape/tn?sessions=114S1`, no `full`, no retry, no second call, on v192 (revision 189); stop if the image line is not v192, on any refusal, or an odd result; not the full 114th and not `115`. Told to him: LegBot is dropped for a finished session by the existing rule (114S1 ended 2025-01-31; read from code, not a run).
2. **Montana 2025 (OPEN-670, OPEN-1618):** **"Yes, load 2025 once (Recommended)".** ONE trigger `openstates-scrape/mt?sessions=2025`, no `full`, no retry, v192; the stored 2027 session untouched; stop on a wrong image line, a refusal, or a "giving up" connection error. Told to him: LegBot is dropped (2025 ended 2025-04-30; read from code); this reverses his 11-23 "2027 only" for this one session.
Both: not inside Sunday 02:00 to 04:30 UTC, after Connecticut, New Hampshire and Texas, one at a time. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
