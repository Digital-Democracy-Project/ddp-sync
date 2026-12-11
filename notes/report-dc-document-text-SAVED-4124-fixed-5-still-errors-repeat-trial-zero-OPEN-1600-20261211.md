# REPORT: D.C. document text SAVED: 4,124 documents now have text, 5 stay errors; repeat trial finds nothing new (Ramon's own words `4235688`; trial `7f1e9ee`; OPEN-1600, OPEN-1070). prod agent, host clock 21:36 UTC

* **Backup first (mode 600, host file, not in a note):** all D.C. document rows (id, bill id, is_error, text, updated time): **4,129 rows, md5 `4fc4b755f77874bd28566985568867db`**; restore point 21:22:53 UTC.
* **ONE save (21:22:55 to 21:35:29 UTC), core `a456b0f69c2470dbf632303f421374ac3fa7318c` in a throwaway copy (`openstates.__file__ = /tmp/core_a45/...`, not installed): `dc: [COMMITTED] 4129 errored docs checked | now_fixed=4124 still_error=5 skipped=0`, `EXIT 0`** (the same numbers as the trial).
* **Repeat trial right after: `dc: [DRY RUN] 5 errored docs checked | now_fixed=0 still_error=5 skipped=0`** (only the 5 are left; nothing new would change).
* **Read-back (production, session `26`):** see the numbers line below. No comparison recompute, no other state, no Voatz. The 5 remaining errors are still unidentified by me (the command prints counts only).
* **Production documents/errored/with text after:** DCDOCS documents/errored/with_text (4129, 5, 4125)

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
