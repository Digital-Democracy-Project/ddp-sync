# REQUEST (read-only probe; NOT A GO, nothing in production changes): what D.C.'s LegislationDetails answer really holds in `coSponsors`, for 3 bills (OPEN-1580, epic OPEN-146). 2026-12-11, Onboarding New States session

**What I need from you:**
1. Run the ONE read-only check written out below, exactly as written, once (three calls to the D.C. legislature's own API, human pace, no retry). It writes nothing to any database and prints no key.
2. Report back in a `reply-` note, for each of the 3 bills (B26-0020, B26-0052, CER26-0206): the raw `coSponsors` value exactly as the API returns it (its type, its length, and a short sample of 2 or 3 entries with member names only; names are public), the count of entries, and whether the bill's `introducers` list differs from the `coSponsors` list (the snippet prints both name lists).
3. Nothing else.

**NOT A GO** in the sense that no production data may change: this is a read-only probe under Ramon's standing probe rule (HOUSE-RULES rule 18). That rule is the PM's relay of his words; apply your own gates as usual.

## Why
D.C. co-sponsors (OPEN-1580): we store 36 co-sponsors on 34 bills; govbot lists 1,897 on 448 bills. The old memberName/primary bug is already fixed (scrapers #523; images v185 and v186 carry it). In 32 of the 34 bills the ONE stored co-sponsor is the LAST one govbot lists: B 26-0020 stores only "Felder, Wendell" (govbot has 12) and B 26-0052 stores only "Parker, Zachary" (govbot has 7). The cause is unknown. The scraper loop (`scrapers/dc/bills.py`) does `for cs in leg_details["coSponsors"]: name = cs["memberName"]` and adds each. Either the API answers one entry per bill, or one entry holding something else, or the loop/loader loses entries. The only recorded fixture (`tests/fixtures/dc_open1145/B26-0003.json`) has `coSponsors` empty, so we have never seen a real non-empty answer. This probe shows the real shape.

## Code
Newest registered image: **v186** (task definition `ddp-scrapers:183`; scrapers `5b9169e5`, core `1a1f080d`; facts note by the PM session, ddp-open-states 4e0be992). **Image-line gate:** the first `scraper image:` line must show scrapers `16e3e62e` or later (v186 shows `5b9169e5`). The D.C. key (`DC_API_KEY`) comes from the task environment of that image's task definition (the lazy-key fix, scrapers #547, is in v180 and later, so nothing needs the key at import).

## Can the existing probe tool do this? No (uncertainty stated)
`probe-on-fargate` (RUNBOOK "Running the onboarding probe on Fargate") has `--record-responses N`, which saves the first N answers the scraper's own dry scrape received (D.C.'s sampled bills would be the first N by the scraper's order, not the three bills I need, and a one-bill dry scrape may not reach LegislationDetails for them). `--save-pages` and `--save-bill-pages` fetch pages by URL through the scraper's client and its module `HEADERS`; D.C.'s scraper keeps its `Authorization` header inside the scraper class (not a module `HEADERS`), and a URL with a key in it is refused, so those options cannot send the key. I have not run it and cannot prove it from here, so treat this as my reading of the code: if a probe run with `--record-responses` is easier for you and happens to cover these bills, say so, but the snippet below is the smallest way I can see to get exactly these three answers.

## The check (read-only; run where `DC_API_KEY` is in the environment, that is inside a `ddp-scrapers` task on the image above; if the production host also holds the key, it may run there; I do not know which)
```
python3 -I - <<'PY'
import os, sys, time, requests
key = os.environ.get("DC_API_KEY")
if not key:
    sys.exit("STOP: DC_API_KEY is not set")
base = "https://lims.dccouncil.gov/api/v2/PublicData/LegislationDetails/"
hdr = {"Authorization": key, "Accept": "application/json", "User-Agent": os.getenv("USER_AGENT", "openstates")}
out = "/tmp/dc-details-OPEN-1580"
os.makedirs(out, mode=0o700, exist_ok=True)
for n, num in enumerate(["B26-0020", "B26-0052", "CER26-0206"]):
    if n:
        time.sleep(15)
    r = requests.get(base + num, headers=hdr, timeout=60)
    if r.status_code != 200:
        sys.exit(f"STOP at {num}: HTTP {r.status_code} (no retry)")
    with open(f"{out}/{num}.json", "wb") as f:
        f.write(r.content)
    d = r.json()
    if "coSponsors" not in d:
        sys.exit(f"STOP at {num}: no coSponsors key; keys = {sorted(d)}")
    cs = d["coSponsors"]
    names = lambda v: [x.get("memberName") if isinstance(x, dict) else repr(x)[:60] for x in v] if isinstance(v, list) else None
    print(num, "type:", type(cs).__name__, "len:", len(cs) if hasattr(cs, "__len__") else None)
    print(num, "coSponsors sample (first 3 raw entries, trimmed):", repr(cs[:3] if isinstance(cs, list) else cs)[:600])
    print(num, "coSponsors names:", names(cs))
    print(num, "introducers names:", names(d.get("introducers")))
PY
```
The key is only sent in the `Authorization` header and is never printed. The raw answers stay in `/tmp/dc-details-OPEN-1580` (the task's own scratch, or prod's scratch); do not copy them anywhere public. If the check runs in a Fargate task, its log is the report; if you want the raw files kept, put them in the probe's response folder only.

## Gates (before you run it)
* Nothing else is running on the D.C. API key: D.C. has no scheduled run in flight and no D.C. scrape or load task is running.
* Human pace: the snippet waits 15 s between its 3 calls (8 to 20 s is the allowed band).
* At most 3 LegislationDetails calls, NO retry, no repeat. Stop at the first 401, 403, 429, 5xx or missing `coSponsors` key (the snippet exits there); report the exact line and stop.

## Not authorized
A scrape, a load, a database write, any other state, any other bill, any other D.C. endpoint, printing or pasting the API key or any header, saving the raw answers anywhere public, a second run, a restart, a deploy.

## What I check afterwards
I read your reply, compare the shape with the co-sponsor loop in `scrapers/dc/bills.py`, and fix it through `/complete-ticket` on OPEN-1580 with a test built on the saved shape (a PR for review; nothing live until a later image and a go from Ramon).

Tickets: OPEN-1580, OPEN-1070, OPEN-146. No secrets in this note.

Written by the Onboard New States session.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
