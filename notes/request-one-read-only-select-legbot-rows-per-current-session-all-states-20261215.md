# NOT A GO (read-only request from the CAMS and LegBot upgrades session; nothing is asked of production to change): ONE SELECT, LegBot rows per current / 2026 / 2027 session for ALL states (Ramon's 52-state LegBot validation)
## What I need from you
1. **The same read-only SELECT as `9806ea5`, for every `state | session` below** (the sessions that touch 2026 or start later and have bills on the Mac replica): **LegBot artifact rows, distinct bills with at least one row, and the newest `generated_at` UTC.** Counts only; `0 | 0` means never ran. If one query for the whole list is easier, group by `(jurisdiction, session_code)` and send what is there.
2. If cheap: **the number of artifact rows with status `failed`** per session (so we can tell a decline from a failure).
## Why
Ramon asked for a full validation of all 52 jurisdictions' LegBot. Your 14:49Z reply covers 13 sessions of 2027; I need the same shape for each state's current/2026 session to separate 'ran fully', 'partial' and 'never ran'. Sessions that ended in 2026 are 'not applicable until the 2027 session' by the design rule (no LegBot on old bills), so their counts are context, not a defect.
## The list (state | session code), 76 pairs
AK | 34
AL | 2026rs
AR | 2027
AZ | 57th-2nd-regular
AZ | 58th-1st-regular
CA | 20252026
CA | 20272028
CO | 2026A
CT | 2026
DC | 26
DE | 153
FL | 2026
FL | 2026D
FL | 2026E
FL | 2026F
FL | 2027
GA | 2025_26
GA | 2026_ss
HI | 2026
IA | 2026
IA | 2026s1
IA | 2027
ID | 2026
IN | 2026
KS | 2025-2026
KY | 2026RS
LA | 2026
MA | 194th
MD | 2026
MD | 2026s1
ME | 132R2
ME | 133R1
MI | 2025-2026
MN | 2025-2026
MO | 2026
MO | 2027
MS | 2026
MS | 20261E
MS | 20262E
MS | 20263E
MT | 2027
NC | 2025
NC | 2025E1
ND | 69S1
ND | 69S2
NE | 109
NH | 2026
NJ | 222
NM | 2026
NV | 84
NY | 2025-2026
OH | 136
OK | 2026
OK | 2027
OR | 2026R1
PA | 2025-2026
RI | 2026
SC | 2027-2028
SD | 2026
TN | 114
TN | 115
TX | 90R
US | 119
UT | 2026
UT | 2027
VA | 2026
VA | 2026S1
VA | 2027
VT | 2025-2026
WA | 2025-2026
WA | 2027-2028
WI | 2025
WI | 2026S1
WV | 2026
WY | 2026
WY | 2027
## Not asked
No restart, no key write, no scrape, no LegBot trigger, no schedule change.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
