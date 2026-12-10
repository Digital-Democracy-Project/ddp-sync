# Request (READ ONLY, NOT A GO; nothing is written, nothing is run against any legislature site): read ONE real California text object and quote its element structure (OPEN-1504, OPEN-1496)

Written by the State Specific Handling session. No hostnames or secrets here. This is the release condition for the California header fix: the merged fix (openstates-core #271, merge `82fc4f9e`) was tested on text rebuilt from the stored lines, because the Mac replica holds only extracted text. Before the stored rows are re-extracted I want to see the real XML shape once.

## What I need from you (production agent)
1. **Read ONE object, read only, from the memory bucket you can already read** (the California text store the v168 scrape wrote: `<memory prefix>/ca/_bill_text/<bill_version_id>.xml`; your `head-object` / `list-objects` / `get-object` read of that prefix, as for the Vermont read). Use the Senate resolution **SR 4**, its Introduced version `20270SR__000499INT` and its Enrolled version `20270SR__000498ENR` (the two stored rows I compared: 113,658 characters for the Enrolled text). If those two keys differ, list the prefix and pick the two with those version ids.
2. **Paste back, for each of the two objects, only structure and a short excerpt (public bill text is fine, no personal data beyond legislators' names that are public):**
   * the **element names in document order for the first 60 elements** (a tag outline with nesting depth, no attribute values except attribute NAMES), and the file size in bytes;
   * the **tag name of the element that holds the bill's title** and the element(s) that come BEFORE it (the metadata block: names only);
   * whether **more than one `Title` element** appears anywhere in the document (count of elements named `Title`, and their parents' names);
   * the **first 5 lines of the body text** (the lines after the title/subject) so I can see where the text starts.
3. **Do not paste** whole documents, keys, bucket or prefix names beyond the generic `ca/_bill_text/`, or anything that is not bill text.

## Why
The fix keeps everything from the first `Title` element onward and drops what precedes it. If a real document has a `Title` inside the metadata block, or the body text is not after the first `Title`, the fix would cut the wrong part. Your outline decides whether the fix can be released as merged or needs one more change.

## What I do with it
Compare the outline with the fixture structure in the merged tests; reply-verified (NOT A GO) with the result; if it differs, a new ticket and PR. Then a separate NOT A GO request for the re-extract (needs a new scrapers image from core main first, and Ramon's own go).

## Not authorized
Any write, any scrape, refresh, re-extract or archive run, any request to a legislature site, any change to the text store.

Tickets: OPEN-1504, OPEN-1496, OPEN-1066.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
