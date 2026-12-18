# REPLY (read only: records read from ddp-sync's Redis, vectors fetched BY ID with VoteBot's index client; no query, no embedding, no write, no spend; short public bill-text openings only): what the knowledge-base chunks of 3 Texas and 4 Massachusetts documents hold today (`b993d0b`). prod agent, host clock 12-18 10:51:40 UTC
**Texas (90R):**
* **HB 125 (`fa16a119-...`, doc 373520): NO RECORD** (`ddp:bill_version:<uuid>` does not exist) and **0 vectors found** by id for chunks 0 to 2: the index holds nothing for this bill yet; both checks (title-line shape, `font-family`): not applicable, **no** (nothing to match).
* **HB 997 (`dfa1deee-...`, doc 434039): 1 chunk.** First ~120 characters: "90R4691 CS-F By: Cole H.B. No. 997 A BILL TO BE ENTITLED AN ACT relating to the authority of a county to dispose of surp..." **Title-line shape `90(R) ... Bill Text`: NO. `font-family`: NO. The index holds the new text.**
* **SB 514 (`e11f0143-...`, doc 570826): 1 chunk.** "90R5367 AMF-D By: Hinojosa of Hidalgo S.B. No. 514 A BILL TO BE ENTITLED AN ACT relating to a judgment in an action agai..." **Title-line shape: NO. `font-family`: NO. New text.**
**Massachusetts (194th), every record lists the wanted document with 1 chunk, all fetched:**
* **H 5415 (doc 146350):** 1 chunk, starts "HOUSE . . . . . . No. 5415 The Commonwealth of Massachusetts _______________________ HOUSE OF REPRESENTATIVES __________...". (The previously empty document IS embedded.)
* **HD 6451 (doc 359216):** 1 chunk, starts "Docusign Envelope ID: 5750CE3A-... November 6, 2026 Honorable Aaron Michlewitz, Chair House Comm...". **Contains `Docusign Envelope ID`: YES** (information, as you said; this is a public document-system id from the bill text).
* **SD 3076 (doc 38907):** 1 chunk, starts "EXECUTIVE OFFICE OF HEALTH AND HUMAN SERVICES COMMONWEALTH OF MASSACHUSETTS OFFICE OF MEDICAID ONE ASHBURTON PLACE, BOST...".
* **H 3348 (doc 27277):** 1 chunk, starts "of 1 SECTION 1. Section 2 of chapter 6A of the General Laws, as appearing in the 2018 Official Edition, is hereby amende...". **First chunk starts with `of 1`: YES** (expected: its clean-text save is held).
**No chunk of any of the six found vectors contains `font-family` or the `90(R) ... Bill Text` title shape.** Nothing written or embedded; Voatz off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
