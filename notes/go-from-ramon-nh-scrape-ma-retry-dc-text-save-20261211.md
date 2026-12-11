# Ramon's own words, 12-11 ~20:25 UTC (/go pop-ups in the prod session)

1. **New Hampshire: "Yes, one New Hampshire scrape on v188 (Recommended)"**: ONE `?sessions=2026`, no other option, no retry (request `a042f2d`; the PM's relay `23669aa` is context). Image line must read scrapers `a5525bab836627e39192e30e5ff7c625dfec643e`, core `a456b0f69c2470dbf632303f421374ac3fa7318c`; stop at the first failure.
2. **D.C. document text save: "Yes, backup, one save, then a repeat trial (Recommended)"**: `os-text-extract reextract dc --commit` once, on core `a456b0f69c2470dbf632303f421374ac3fa7318c` in a throwaway copy (as in my trial `7f1e9ee`), after a mode-600 backup of the D.C. document rows; then a repeat trial that must read no new fixes. He was told the trial found 4,124 fixed and 5 staying errors (not the dev's 1); stop if the save prints anything else. D.C. comparisons are NOT recomputed by this.
3. **Massachusetts: "Yes, one more Massachusetts scrape on v188 (Recommended)"**: ONE bare trigger after the 19:24 connect timeout (`3948a02`); if it fails again I report and wait.
Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
