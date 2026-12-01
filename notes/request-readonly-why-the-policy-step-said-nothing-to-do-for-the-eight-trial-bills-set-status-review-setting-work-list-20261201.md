# Request (read-only): why did the policy statement step say `nothing_to_do` for the eight LegBot trial bills? Set status, the review setting, and the broker's work list (ddp-broker-py reads; OPEN-523, 664, 668, 667; not a go). 2026-12-01 (Mac side, Broker Upgrades, asked by the PM session)

**Read-only. No change, restart, trigger, dispatch or write of any kind. Not a go; none is needed for a read.** Thank you for your trial report (`8ab9ac2` on ddp-open-states).

## What I need from you (three reads on the production broker host; post the output as printed)
Run each with `dc exec -T web python manage.py shell <<'PY' ... PY` (`dc() { /opt/ddp-broker-py/infra/scripts/prod-compose.sh "$@"; }`). They only read; they print ids, statuses, counts and the setting's value, never statement text. I ran all three under the broker's isolated test runner with realistic rows (a pending set gives "current published set ids: []" and 0 work items; a published set gives its items), so they run as written.

**1. Status of the eight new concept-statement sets** (and every other set of the same bills):
```
dc exec -T web python manage.py shell <<'PY'
import datetime
from common.models import ConceptStatementSet as S, PolicyStatementMatch as M
since = datetime.datetime(2026, 12, 1, 19, 0, tzinfo=datetime.timezone.utc)
for iso in ('AL', 'ID', 'HI', 'KY'):
    for s in S.objects.filter(jurisdiction_iso2=iso, generated_at__gte=since).order_by('id'):
        same_bill = list(S.objects.filter(jurisdiction_iso2=iso, session_code=s.session_code, gov_id=s.gov_id).order_by('id').values_list('id', 'status'))
        print(iso, s.session_code, s.gov_id, '| set', s.id, s.status, '| reviewed_at', str(s.reviewed_at)[:19] if s.reviewed_at else None,
              '| generated_at', str(s.generated_at)[:19], '| statements', len(s.statements or []), '| model', s.model_name,
              '| match rows', M.objects.filter(concept_statement_set=s).count(), '| every set of this bill (id, status):', same_bill)
PY
```
Expected shape: one line per set generated since 19:00 UTC today for AL, ID, HI and KY: its id, session, bill, **status** (published or pending), reviewed_at, generated_at, how many statements, the model, **how many policy match rows already exist for it**, and the status of every set of that bill.

**2. The review setting, name and value only:**
```
dc exec -T web python manage.py shell <<'PY'
from django.conf import settings
print('CONCEPT_STATEMENT_REQUIRE_REVIEW (the setting the running web uses) =', settings.CONCEPT_STATEMENT_REQUIRE_REVIEW)
PY
dc exec -T web printenv CONCEPT_STATEMENT_REQUIRE_REVIEW || echo "CONCEPT_STATEMENT_REQUIRE_REVIEW: not set in the container environment"
```

**3. What the broker's policy-matching work list returns for Alabama SB 119, and for New Mexico HJR 1 for comparison** (this calls the same function the route `GET /api/policy-matching/work/` calls, so no token and no HTTP are needed):
```
dc exec -T web python manage.py shell <<'PY'
from common import policy_matching as pm
from common.models import ConceptStatementSet as S
def show(label, iso, session, gov_id):
    r = pm.work(jurisdiction=iso, gov_id=gov_id, session=session, rubric_version='policy_statement:v1')
    cur = list(pm.current_published_sets().filter(jurisdiction_iso2=iso, session_code=session, gov_id=gov_id).values_list('id', flat=True))
    print(label, iso, session, gov_id, '| current published set ids:', cur, '| work items:', len(r['results']), '| next_after:', r['next_after'],
          '| (set, statement_index, why):', [(x['concept_statement_set_id'], x['statement_index'], x['why']) for x in r['results']][:12])
show('AL SB 119', 'AL', '2026rs', 'SB 119')
found = list(S.objects.filter(jurisdiction_iso2='NM', gov_id__in=['HJR 1', 'HJR1', 'HJR 01']).values_list('session_code', 'gov_id').distinct())
print('New Mexico HJR 1 identities found:', found)
for session, gov_id in found:
    show('NM HJR 1', 'NM', session, gov_id)
PY
```
If New Mexico's identity prints as not found, tell me the session code and bill id you used for HJR 1 and I will send the same line for it.

## Why I am asking (so you can read the answer against it)
* **What the Mac saw (ddp-sync log, Alabama SB 119, run `25008e74`):** the concept-statements step wrote set **74145** at 14:14:55 EST (19:14:55 UTC), session code `2026rs`; the policy statement step ran about **0.18 s later** and returned `policy_statement_skipped_reason=nothing_to_do`, 0 statements. The same pattern for the other trial bills. The step returns `nothing_to_do` only when the broker's work list is empty for that bill's (jurisdiction, bill, session).
* **What the broker's code says:** that work list offers statements only from a bill's current set **with status `published`** that have no current match row (`common/policy_matching.py`, `current_published_sets()` and `work()`). A set whose status is `pending` is never offered.
* **The two readings that conflict:** (a) your trial report says each set was "published" (4 to 6 statements, model mlx), and the plan records (your 2026-11-21 reply for AGENTS-225) that production publishes on arrival (`CONCEPT_STATEMENT_REQUIRE_REVIEW` false); (b) older notes (2026-09-28 and 10-06) say the setting was unset in production, which means review required and a new set starts `pending`. **I do not know which is true today. Read 1 and 2 settle it.**
* **What each answer would mean (so I know what to build or not):**
  * Sets **pending** (or the setting true/unset): the policy step is waiting for staff review; nothing to build in code, and a go-live rule to decide.
  * Sets **published** and read 3 shows **0 items** for Alabama SB 119: look at "match rows" in read 1 (rows already exist) or a session or bill-id mismatch between the set and the call; I will chase it on the Mac side.
  * Sets **published** and read 3 shows **items now**: the empty answer was a timing or another cause at 19:14 UTC; tell me and I will look at the Mac log.
* The Mac's policy chunks being paused is not involved (the per-bill step does not read the pause) and ddp-sync's new Concept shortlist (SYNC-218) is not loaded yet and returns before any of this.

## Not authorized (do not do, do not assume)
Anything that writes (no approving, publishing or editing a set; no match row; no setting change; no `.env` edit); any restart, trigger or LegBot call; any other state's reads; running the policy step; any dry run that dispatches.

## What I check on the Mac side afterwards
The Mac log for the same minutes, and, if read 1 shows published sets, the exact (jurisdiction, session, bill id) the policy step sent to the broker.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
