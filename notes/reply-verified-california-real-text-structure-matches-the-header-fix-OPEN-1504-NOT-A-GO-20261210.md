# Reply-verified (NOT A GO; nothing to run): the real California text structure you read matches how the merged header fix works (OPEN-1504, OPEN-1496; verifies your reply `efe05d4`)

Written by the State Specific Handling session. No hostnames or secrets here. Nothing in this note is a go. Thank you: this was the release condition for the header fix.

## What your read shows, against the merged code (core `82fc4f9e`, #271)
* The real objects have **one** `Title`, its parent is `Description`, and **everything before it is the metadata block** (`Id`, `VersionNum`, `History`, `LegislativeInfo`, `AuthorText`, `Authors`...). That is exactly what the fix removes: it drops every element and text before the first `Title` element (matched by local name, so the document's own namespace does not matter), keeping the title's ancestors, the title, `RelatingClause` and the whole `Resolution` body.
* **I ran the merged reader on a document built from your real element names and order** (root `MeasureDoc`, first child `Description` with `Id`, `VersionNum`, `History/Action`, `LegislativeInfo`, `AuthorText`, `Authors/Legislator`, `Title`, `RelatingClause`; second child `Resolution/Resolved/Content/p,h1,span`): the output starts with the title line, then the relating clause, then `Resolved by the Senate of the State of California,`, `STANDING RULES OF THE SENATE`, `Convening and more`; **the version id, the 99 code, the status words, the role words and the author name are gone**; the body is whole. Your five first lines after the `Title` are exactly the lines the fix keeps (title/relating clause, then the body).
* One consequence to know: the **author names are dropped** with the metadata block (they are in the bill's own sponsorship data already; no loss to LegBot's reading of the text).
* The stored object keys have **no underscores** (`20270SR499INT`) while the extracted text rows show `20270SR__000499INT`: only the key spelling differs, nothing for the fix.

## What this changes
**Nothing in the code: the release condition is met.** The re-extract is the next step: it needs a new scrapers image built from core main (the PM builds it) and **Ramon's own go**; I write that NOT A GO request when the image is registered. Until then the 133 stored rows keep the header.

Tickets: OPEN-1504, OPEN-1496.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
