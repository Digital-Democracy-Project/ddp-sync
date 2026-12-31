# REQUEST (NOT A GO; dev agent, State Specific Handling, 2026-12-31 ~21:30 UTC) for the prod agent: the exact request bodies for the Massachusetts 194th re-summary run (bills whose summary was written, then REJECTED by a review, with no approved summary on any version). Ramon wants it; YOU call it, on his words at prod, AFTER the Washington run has ended.
**Ramon's words (relayed by the PM from the PM session, ~21:20 UTC, on the Massachusetts summary gap): "do the 893 rejected. 3441 have no text, so nothing to summarize, and the 1552 are probably too short and got declined by legbot (my guess)"; and earlier "let's run it through legbot so we have content on the pages. MLX will be idle after the washington run".** Same route and shape as the Washington 268 note `fd42586`: the Mac ddp-sync's explicit-list mode (`POST /trigger/bill-artifact-generation`, SYNC-63), explicit lists only, never the whole session, `include_org_research` false (no metered cost), no "automated trigger" header, the base address and key production ddp-sync already uses (neither written here). Nothing here is a go; nothing runs before the Washington run ends.
## What the 893 are, read on the Mac replica (SELECT only, counts only)
The PM's list (broker, select-only): 893 Massachusetts `194th` bills, all with the matching bill number on the replica. **890 of 893 have archived text of more than 140 characters and no error document; 3 do not (HD 5670, HD 6358, SD 4261): they are DROPPED from the bodies below (890 remain).** Every one has exactly one stored version. Kinds: H 382, S 300, SD 147, HD 64. **Sizes (longest stored version): median 567 characters (many are one-paragraph "An Act ..." filings), 90th percentile 25,084, 99th percentile 237,351, largest 640,499; 31 bills above 100,000 and 66 above 50,000; about 13 million characters in all (Washington's 268 were 0.9 million).** So this list is mostly tiny bills plus a heavy tail.
## Two things I do NOT know and prod can read (read only, before any run)
(1) **Which artifact types the 890 already have on the broker, and their status and review state** (counts by type x status x approved/rejected): an explicit-list run re-writes each type it is asked for **in place** (in Texas the writes updated the existing rows, `created=False`); I find no skip of a type that is already complete and approved in the code. **A full 8-type run would therefore also overwrite any already-approved pros/cons, vote frames, organisations, impact and topics on these bills.** (2) **Whether an in-place write keeps the old rejected row as history** (the PM wrote "stay as history": I cannot confirm it from here) and what a re-DECLINED bill shows afterwards (a `failed` row where the old rejected summary was: the page shows nothing either way, since the old one was rejected).
## My recommendation: summary only, in three steps (Ramon decides)
**Why summary only:** Ramon's goal is "content on the pages"; the summary is that content; it avoids overwriting approved types and cuts the time to about a third (in the Washington run `bill_summary` was about 9 s of about 31 s per bill). **Artifact types in the bodies below: `["bill_summary"]`. If Ramon wants all 8, change that one line to the 9-type list of `fd42586`; the time then is about 8 hours, not about 2.5.**
**Step 0, a sample of 10 (run first, about 10 minutes):** four tiny bills, three mid-size, two of 25,000 to 100,000, and the smallest one above 100,000: so the first read covers every size. **The PM (or whoever can read the review state) looks at the 10 summaries on the broker** before the rest is released: the first rejection reason is unknown, so a redone summary may be rejected again; 10 pages cost nothing and show whether it is worth running the other 880.
**Run A (850 bills, 100,000 characters or fewer), then Run B (30 bills above 100,000, one run on its own):** B last because each of its bills can take 5 to 15 minutes (a 245,773-character Texas bill took 287 s for 7 artifacts) and a stalled one must not hold the pages of the 850 behind it.
## The bodies (set `dry_run` true first, then false; nothing else changes)
**Step 0, sample (10):**
```json
{
 "jurisdiction_iso2": "MA",
 "session_code": "194th",
 "artifact_types": [
  "bill_summary"
 ],
 "include_org_research": false,
 "include_concept_statements": true,
 "include_policy_statement": false,
 "limit": null,
 "retry_failed": false,
 "full_sweep": false,
 "regenerate_changelog": false,
 "dry_run": true,
 "background": true,
 "bill_candidates": [
  {
   "gov_id": "H 4308",
   "bill_openstates_id": "e834a8de-3c13-4697-ac95-0efb92b2d41e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4369",
   "bill_openstates_id": "5a75a736-d62a-4b9b-8a7e-1e168ed79c6f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4376",
   "bill_openstates_id": "78f31dab-07d4-4299-9f52-54a46c64e982",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4393",
   "bill_openstates_id": "b23bb50e-c48d-4211-95c5-229a08709613",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5349",
   "bill_openstates_id": "ff0de2eb-3826-4054-8514-d2efe786c905",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5489",
   "bill_openstates_id": "1e072ed1-2401-44e4-aece-79d1c099827a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5490",
   "bill_openstates_id": "d97b1b0a-fa06-46ea-b8cf-13500c95aa84",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 2026",
   "bill_openstates_id": "cbc1e6bf-ceb2-49c9-8364-2d45e595c9b8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4265",
   "bill_openstates_id": "dab8b1f5-20cd-4fb7-85e4-372ee8303cf3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2655",
   "bill_openstates_id": "d71c9e4a-dd38-4a45-bf48-fe701f4217e9",
   "live_url_fallback": ""
  }
 ]
}
```
**Run A (850):**
```json
{
 "jurisdiction_iso2": "MA",
 "session_code": "194th",
 "artifact_types": [
  "bill_summary"
 ],
 "include_org_research": false,
 "include_concept_statements": true,
 "include_policy_statement": false,
 "limit": null,
 "retry_failed": false,
 "full_sweep": false,
 "regenerate_changelog": false,
 "dry_run": true,
 "background": true,
 "bill_candidates": [
  {
   "gov_id": "H 4271",
   "bill_openstates_id": "671fe436-986d-4741-a15f-907c5f66be4e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4294",
   "bill_openstates_id": "441cfbcc-e2c6-4593-8d43-9eb074d82b8c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4398",
   "bill_openstates_id": "a8456502-c487-4d95-b2a6-d2e272488456",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4403",
   "bill_openstates_id": "67adf845-05e3-4989-8faf-77d91e21ad58",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4433",
   "bill_openstates_id": "6d457bec-8563-4de9-97e5-573a14e827fb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4436",
   "bill_openstates_id": "8c8eb97a-637c-4205-9a50-325b81d604ba",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4446",
   "bill_openstates_id": "fc1eae89-fded-40eb-b56a-c76cd255f0b7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4447",
   "bill_openstates_id": "05f7557b-37ef-4bf6-ab5a-f82a9a8ded8b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4455",
   "bill_openstates_id": "373322e3-563b-4fa2-afac-baab754421b0",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4458",
   "bill_openstates_id": "81ad7425-9bca-4838-8d74-58701a366190",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4461",
   "bill_openstates_id": "ad7a154b-0241-4f50-be13-fe861d7902b8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4462",
   "bill_openstates_id": "fa14e6f1-9d6c-4803-b09d-fb7079b03552",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4471",
   "bill_openstates_id": "be5e726c-1423-456c-a68f-2162eb6d5cb2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4472",
   "bill_openstates_id": "78fddab7-aaf7-41c8-96a5-47267e9c2214",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4480",
   "bill_openstates_id": "2261a7a6-b434-4ec4-bf9c-b000e21d344b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4481",
   "bill_openstates_id": "8edd1144-7b01-4818-a864-d4e2a75916cf",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4484",
   "bill_openstates_id": "8395a2a6-91ba-4fd3-9c07-f38ae871ee03",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4485",
   "bill_openstates_id": "d6d716f0-4d71-4a0b-9976-90734c789611",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4486",
   "bill_openstates_id": "888d86c1-9f4b-4784-9d8a-1510f75dd197",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4516",
   "bill_openstates_id": "b03c91ff-272e-442f-add8-35fa8a64233a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4517",
   "bill_openstates_id": "a6fa9956-18f7-45aa-b741-36ded4e88447",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4518",
   "bill_openstates_id": "52f4cefc-8fa7-43c2-ae26-ab2c5ab9fd91",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4519",
   "bill_openstates_id": "9535baca-ba37-404a-8e30-39c64987b6ec",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4520",
   "bill_openstates_id": "66010f2d-9a6f-46a8-bd08-58a38bdc3540",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4527",
   "bill_openstates_id": "64065af3-af80-4555-a7ab-b5982f127098",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4528",
   "bill_openstates_id": "11056bac-77ad-4269-a72f-dfde93c3d105",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4529",
   "bill_openstates_id": "e2662604-301c-4bd9-a3d9-12c62f0702b5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4535",
   "bill_openstates_id": "6c3e8de5-2210-4892-b26e-6b0f522c68d4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4540",
   "bill_openstates_id": "df2c161c-b2cb-46fa-a9de-d2b37987347b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4541",
   "bill_openstates_id": "137ac942-a389-46ea-96e1-7a68b0366b5a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4560",
   "bill_openstates_id": "aeb57905-803d-4cd5-bcf9-9d66fe359fb0",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4564",
   "bill_openstates_id": "9e55d932-6310-4a5d-8f24-7ad05773f1ab",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4567",
   "bill_openstates_id": "76d7fa82-d151-4fc9-a6aa-5cb485c955c4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4586",
   "bill_openstates_id": "e13d6b7b-985a-42fa-b9b6-4ca8eb7ee395",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4592",
   "bill_openstates_id": "9c3756d0-43d7-4270-9837-b50ebac4ae73",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4593",
   "bill_openstates_id": "9e4228b2-a825-4902-98e8-f01ee4ac82e3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4594",
   "bill_openstates_id": "ef262960-dea6-4ddf-a192-d7410bf4962e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4595",
   "bill_openstates_id": "11938324-0458-425e-bab4-2c8c75379563",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4598",
   "bill_openstates_id": "f7615568-b351-4e91-a268-e6b378490086",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4600",
   "bill_openstates_id": "53bc4dd2-0c56-4a38-aa74-65e3558cad91",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4606",
   "bill_openstates_id": "46cc722e-ec6b-411e-b0fd-161c20d37961",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4626",
   "bill_openstates_id": "a5ed2af0-b401-421b-9b97-84c5782d2ee7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4627",
   "bill_openstates_id": "17b06cc6-6e80-43b2-a47e-315f51af0f1a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4628",
   "bill_openstates_id": "6f996ca0-a352-4358-a5ba-c8d1dc684d0c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4629",
   "bill_openstates_id": "9faefef5-ffea-4892-a97e-5fcd46d0664d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4630",
   "bill_openstates_id": "e83079f1-446f-4d1d-b348-3e93c517eaf4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4631",
   "bill_openstates_id": "3f682126-2b88-4521-8d02-2a540f715864",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4654",
   "bill_openstates_id": "2a13fc0d-5286-4476-b5eb-f0ed5aebb9d1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4655",
   "bill_openstates_id": "af4be5fe-f496-4076-a89d-d00104cd4fc4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4677",
   "bill_openstates_id": "117869d6-96cd-4a40-aba6-ca00897a4d16",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4682",
   "bill_openstates_id": "030c5cfe-80fe-464e-9cbb-322be2acdc12",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4704",
   "bill_openstates_id": "108a5f31-94a3-44b0-b1fa-a785a1bb2aa8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4705",
   "bill_openstates_id": "72fd85cb-37d1-4e12-aac7-9ce1d63b9718",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4708",
   "bill_openstates_id": "ab9154aa-d373-468f-88b7-4ab5f77c3b99",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4709",
   "bill_openstates_id": "2ab16542-fca0-4c4b-8a16-1ed5fbaa91a4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4710",
   "bill_openstates_id": "c14c7a5f-94f3-4981-a9a4-290867ba578d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4711",
   "bill_openstates_id": "9014565f-b526-4785-bc30-ff653ff91ea4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4714",
   "bill_openstates_id": "c50e6471-0ab6-4bef-aafc-090790abd827",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4715",
   "bill_openstates_id": "dd26b88e-b7bb-4267-9829-82586a195d89",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4724",
   "bill_openstates_id": "bec159d3-aa40-4b66-b57d-249f2ba15867",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4725",
   "bill_openstates_id": "a6f97acf-421c-49ee-a544-e6484dc97f31",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4726",
   "bill_openstates_id": "1a1e79b1-13ae-4349-9688-336cef09cc45",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4727",
   "bill_openstates_id": "28be7e01-ae26-47e0-ab13-c1c952856b6d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4731",
   "bill_openstates_id": "982ec6b2-517b-49ee-b4ab-f619c96447be",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4732",
   "bill_openstates_id": "9cb52894-47e4-4609-bd48-41503805458a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4733",
   "bill_openstates_id": "f7af2a4f-356b-491f-8c6e-997eeb7749ac",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4734",
   "bill_openstates_id": "4c16a53d-eb4c-4625-a9aa-ec0ecf8df552",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4735",
   "bill_openstates_id": "77f2d352-3190-454b-971d-2f59506d9739",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4743",
   "bill_openstates_id": "be777294-7fba-4f7b-b06c-f098efe3a7ad",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4765",
   "bill_openstates_id": "e2a3b1b3-2fbd-4a0d-baff-7afc1900de77",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4766",
   "bill_openstates_id": "e6d52b62-5296-441f-b384-7719836d10cb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4771",
   "bill_openstates_id": "e5a5c8f3-efd7-4b5e-be2d-e31a904dfde9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4773",
   "bill_openstates_id": "3cc6acb2-462a-4fe2-9594-d8a0b7ba9b93",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4775",
   "bill_openstates_id": "c32832a9-7795-480d-8a18-9e360dd34fc4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4776",
   "bill_openstates_id": "0f6de5d1-3921-4f2e-8e55-379eef4a3159",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4777",
   "bill_openstates_id": "cb995107-2ef0-43ee-a3a8-bbb8cbe7927e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4778",
   "bill_openstates_id": "3ddea793-6647-475e-b846-0ebe294c1565",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4779",
   "bill_openstates_id": "9a99ed0b-04fc-4f07-9517-0b388eb8a82c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4780",
   "bill_openstates_id": "0325ed1d-c714-4e47-b3f8-816db62b7e03",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4785",
   "bill_openstates_id": "3663a52f-bb9e-4cce-8e4b-644a5687a453",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4786",
   "bill_openstates_id": "8fabe965-f362-4e2f-8324-b5674158a8e9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4787",
   "bill_openstates_id": "eb840234-e2c7-4d50-9526-8e4c43dbc4ed",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4788",
   "bill_openstates_id": "1f004257-f02c-4beb-ab01-134efb8df39b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4789",
   "bill_openstates_id": "cfcdea1a-9a5e-4f74-aba8-853e9a91e93e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4790",
   "bill_openstates_id": "90b49b47-cc12-4920-81f9-c7d8cab29c8c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4791",
   "bill_openstates_id": "22d2e794-ea92-41cc-93d9-9f0a93f769c2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4792",
   "bill_openstates_id": "9b2e9de2-cfab-47ef-a476-4010616615bf",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4793",
   "bill_openstates_id": "2c7e195a-52b3-4fff-ac74-62184fd1dd12",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4794",
   "bill_openstates_id": "3c820069-eb86-4d0c-9ed8-ab684561d31f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4800",
   "bill_openstates_id": "b607eca0-74b3-40a4-8473-4b16199c6b68",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4801",
   "bill_openstates_id": "c25df47d-fb72-41ae-89e6-1f7e29ea6cb9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4802",
   "bill_openstates_id": "e628ed17-18c7-4995-a63d-3a56483daff2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4803",
   "bill_openstates_id": "bce1a101-ff56-4037-b7e2-bea50771be77",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4818",
   "bill_openstates_id": "8339579a-4faa-46bf-87d5-84ef592a3723",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4819",
   "bill_openstates_id": "c676d792-f2cd-4110-92c3-0a0ee45054ce",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4820",
   "bill_openstates_id": "4feede1f-4ad3-4374-99b5-b3d2ff423854",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4821",
   "bill_openstates_id": "a1bc1526-0fd0-48a7-9b45-4d79dfa147fd",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4822",
   "bill_openstates_id": "2b40fabd-dd0d-447b-8778-34996a75923d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4824",
   "bill_openstates_id": "bd2bc1f3-f2f6-49e6-9df0-002581bc6b03",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4825",
   "bill_openstates_id": "77839db7-27c2-4514-ac11-2004b61516ff",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4828",
   "bill_openstates_id": "375f92a7-b386-4e0d-875c-6a8ceacf4e85",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4836",
   "bill_openstates_id": "856c072b-8031-410a-8328-b6b529dd27a0",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4837",
   "bill_openstates_id": "3057cabd-be1b-49f6-9393-e195ce0f04cd",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4841",
   "bill_openstates_id": "a363d8bd-2228-42eb-92de-3e94ad01aac1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4847",
   "bill_openstates_id": "3010115d-0eed-44bd-8807-dca5badca30d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4850",
   "bill_openstates_id": "5461931a-d75c-41eb-be24-750b0f303859",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4863",
   "bill_openstates_id": "1bff6d22-ee5a-401c-be76-48c14fb0bfde",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4864",
   "bill_openstates_id": "84d6b6fa-3df2-45ff-9db4-4916221ac253",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4865",
   "bill_openstates_id": "bb283c57-0f61-4b26-9b6f-c0b868935134",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4866",
   "bill_openstates_id": "6e4c89de-84f6-48b6-9616-8f01573e5dc1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4871",
   "bill_openstates_id": "9bdce5b3-674f-4330-8190-c1c1811ba6c9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4872",
   "bill_openstates_id": "e0bc235a-f3b8-4d6f-b953-e2ec18542ea5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4873",
   "bill_openstates_id": "886a6831-e0b1-4de5-b4d8-2a14071d38b7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4874",
   "bill_openstates_id": "3c617152-d369-4ccb-8cf9-94d8a689856a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4875",
   "bill_openstates_id": "82a3f36c-d3a1-4753-97cf-d9128c3ee184",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4883",
   "bill_openstates_id": "36d4ccfd-201a-4c7f-814c-9141ba49556c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4884",
   "bill_openstates_id": "b2d5fd99-565d-4ab8-b44b-aa1e5fa8e45a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4885",
   "bill_openstates_id": "525fe3fd-8464-45be-b604-93c5f63058ee",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4886",
   "bill_openstates_id": "f9023004-cc50-45d4-a028-3edc8baad208",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4889",
   "bill_openstates_id": "40ca0eca-0691-439f-9fd9-1624f53f01ab",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4904",
   "bill_openstates_id": "a79bffc4-68d1-4c7e-9566-95e29acfb60a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4905",
   "bill_openstates_id": "fb8af54d-9322-4c6f-8af0-c7a06e11190e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4906",
   "bill_openstates_id": "853194c1-0c6c-4492-9e5b-89e5d2fd4c29",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4913",
   "bill_openstates_id": "c6d84655-a53d-4945-8d28-8bf2c21cf6b9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4915",
   "bill_openstates_id": "1242eb8d-495b-401b-bc6d-6e40f0bc4e85",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4918",
   "bill_openstates_id": "46205188-b802-42f2-85f5-570f7b650005",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4919",
   "bill_openstates_id": "29da8b95-d97b-4d0f-a8a2-81de8cc2ea86",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4920",
   "bill_openstates_id": "0b7e61fe-7226-469b-829b-b9e177d0fc1d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4921",
   "bill_openstates_id": "643b03fc-6c2c-4c1c-8b8f-78995cc6a70c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4922",
   "bill_openstates_id": "8deb3830-ad7d-4196-8ac8-ce852da87b4f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4923",
   "bill_openstates_id": "6435d6c8-defb-4ba8-9248-fed40b45411e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4925",
   "bill_openstates_id": "1fa54a84-f7e5-4615-b214-6dab82384d86",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4926",
   "bill_openstates_id": "755c930e-af49-4afc-999b-3c1668c52bec",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4928",
   "bill_openstates_id": "626e2bb1-fd55-4489-bda6-adc93df38459",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4929",
   "bill_openstates_id": "b5643792-c079-4c6d-a997-4a1abf38be66",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4930",
   "bill_openstates_id": "57591ec3-8340-4430-a373-01858f1e1578",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4931",
   "bill_openstates_id": "1e03bc32-0cfe-451e-ae45-b0e47f87be7a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4932",
   "bill_openstates_id": "10381694-b97e-4bb5-926c-3d37e10b94a9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4965",
   "bill_openstates_id": "142597b7-7dd8-4a8c-b990-16909ff28da5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4966",
   "bill_openstates_id": "053c07c8-b341-46db-afd8-3f18758e1834",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4967",
   "bill_openstates_id": "229b0e02-3002-4097-b6d1-70a49de48418",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4968",
   "bill_openstates_id": "40503bcc-1d91-4572-8258-140273e3b913",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4969",
   "bill_openstates_id": "eebb3273-0d0a-41b9-b64e-9a12c25ac4fe",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4970",
   "bill_openstates_id": "a598748d-f64f-45ad-aa57-af828db4eac4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4984",
   "bill_openstates_id": "ec843939-7b6b-44c5-8783-d34a13be56dd",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4985",
   "bill_openstates_id": "e63089ae-8ec0-4561-ba8d-a07dd86eab5d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4988",
   "bill_openstates_id": "56a3c1f4-47a1-4be5-a7eb-b4c9642fd4b7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4989",
   "bill_openstates_id": "e6494edf-f4d9-449f-9e2b-773724f5d18b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4990",
   "bill_openstates_id": "ead26bd4-73d5-4c8d-839b-747bffd131a7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 4991",
   "bill_openstates_id": "33105f70-46fc-4e2c-9e22-37c038c0abc2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5011",
   "bill_openstates_id": "87d533f1-6e36-49f0-b68b-a47aa0591349",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5048",
   "bill_openstates_id": "8ae6573e-e2d0-4e71-b9e7-f9dff91a8a3d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5049",
   "bill_openstates_id": "319db5a6-55ee-43a1-ad36-66584de1e542",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5064",
   "bill_openstates_id": "f9bb2b55-e3b6-45a5-a67f-0e404667ab66",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5065",
   "bill_openstates_id": "041e9a9c-4286-4ece-afdd-704ee2455e8a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5066",
   "bill_openstates_id": "e691c165-18dd-4ea3-b717-ddbd644aa55a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5067",
   "bill_openstates_id": "d5d12295-ea0e-4f7e-af81-a8df696eafcf",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5068",
   "bill_openstates_id": "717bacfd-7dd8-4299-9a11-c430fea1152a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5069",
   "bill_openstates_id": "39c1be7d-9c19-424a-9779-16bb8d47c623",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5070",
   "bill_openstates_id": "ea36f2ba-9d60-4d09-b951-de022e4c6e3d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5071",
   "bill_openstates_id": "3dcf3015-94bd-485c-9ea3-69a1efd0d8a8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5072",
   "bill_openstates_id": "f1b9b802-38cb-44a4-b6ee-f8fcd477fe26",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5073",
   "bill_openstates_id": "74dc29b1-7e10-4aea-b9d5-cf88bc920c0b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5074",
   "bill_openstates_id": "4b369346-43b7-4dc1-901c-f2cd64e85f61",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5077",
   "bill_openstates_id": "036cc5b1-686a-4061-9da5-68996f4dd351",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5078",
   "bill_openstates_id": "9ef69edb-1d94-4b65-a2d8-35c875493ef7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5079",
   "bill_openstates_id": "6f020b28-8679-4e3b-a9a4-8efad43c0ed8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5080",
   "bill_openstates_id": "fcfc3e90-300d-4c21-8f49-ca053921d974",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5081",
   "bill_openstates_id": "978dfd79-7686-4372-b321-a12dad574795",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5082",
   "bill_openstates_id": "ed583e7c-5340-4402-90db-6a3a0f9ec5ae",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5100",
   "bill_openstates_id": "732066c1-4978-4937-b27e-547e16140c8f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5101",
   "bill_openstates_id": "2de5fd82-f32e-470e-8ac0-e3b9f2d7332d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5104",
   "bill_openstates_id": "b6883b0d-59ce-4c34-a239-ab03eb3ca114",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5105",
   "bill_openstates_id": "1d2e1c5c-a496-4d53-8e6a-0ef3a4568ac6",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5106",
   "bill_openstates_id": "3530dfcd-e5f7-495c-970d-1dfd15d38f81",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5117",
   "bill_openstates_id": "11668997-a36b-4b4b-8efe-af8df3a9486d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5118",
   "bill_openstates_id": "448ffb35-c6bc-4782-abc1-5e9bb9f98564",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5119",
   "bill_openstates_id": "b5da5530-3888-4c59-8dd7-fcd512ab5a98",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5120",
   "bill_openstates_id": "2a2b6959-6b6f-417a-b78e-c25bb736159c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5121",
   "bill_openstates_id": "33ded981-bd17-47a6-8a50-8f928a746a3d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5122",
   "bill_openstates_id": "daa70e2a-e8ca-450c-a83a-736687d98afb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5123",
   "bill_openstates_id": "3e8e1856-1085-4282-bf63-92f6fe642a5d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5124",
   "bill_openstates_id": "bd34e719-b362-4a11-a6b3-b9940dad224e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5133",
   "bill_openstates_id": "96c0d776-efea-4111-874a-87450855f144",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5134",
   "bill_openstates_id": "2ae2c971-5a7b-4afe-bfcd-7db5b38792dc",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5135",
   "bill_openstates_id": "3a5f636d-2fd7-4d45-bd69-35be3cc4fe53",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5147",
   "bill_openstates_id": "a946007a-1068-4391-a540-9dc16d5c297a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5149",
   "bill_openstates_id": "e8e4e713-283f-4fc5-a3cc-f9de4d765f04",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5150",
   "bill_openstates_id": "57b93ec2-a632-42dd-a73a-9a51a25a32fc",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5152",
   "bill_openstates_id": "6877073b-9fba-4eff-a8f3-968c445b0982",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5153",
   "bill_openstates_id": "4e68fb85-8192-4d72-8cd8-aca443b79828",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5155",
   "bill_openstates_id": "f56bf75c-dbe4-4dbe-9da2-08bbfff0c206",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5156",
   "bill_openstates_id": "861f0ae3-d502-4e69-9fb0-5201073d4dc7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5163",
   "bill_openstates_id": "228a58b2-954e-491e-9a32-dc1d189546ad",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5164",
   "bill_openstates_id": "4442b30b-b281-48f7-988a-43cc2bb6b046",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5165",
   "bill_openstates_id": "e37ce736-756a-4d32-9aad-de6d399cc8b5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5166",
   "bill_openstates_id": "155764e6-e8a9-4ed1-af70-5fafd2d118c4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5167",
   "bill_openstates_id": "0c55435e-6b1f-4700-9eb2-e33e23fcb47a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5168",
   "bill_openstates_id": "bc88db97-2bb4-474f-af24-b6f4613bf0f8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5169",
   "bill_openstates_id": "a84adf3f-680e-4728-bc3d-04d0ae2882fe",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5170",
   "bill_openstates_id": "700f1c0d-e5e7-4c94-a1dd-1395b580da98",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5172",
   "bill_openstates_id": "f34c0610-535b-4bb0-b6cf-cccb970d5961",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5173",
   "bill_openstates_id": "01fa5f04-c7fb-4aa4-b120-ec777dd82db5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5178",
   "bill_openstates_id": "fac83eb3-b76a-4d6b-91b9-025d0f4d086b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5179",
   "bill_openstates_id": "87da345b-b0a1-4cf7-8511-06919c7f4aa2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5180",
   "bill_openstates_id": "26bf1792-e850-4003-b34f-ec3eca3e4368",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5181",
   "bill_openstates_id": "d127d553-bfac-4d56-b684-7582894992bf",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5182",
   "bill_openstates_id": "33b9b3ba-08a4-40f8-bdfa-b1796f84fbf7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5183",
   "bill_openstates_id": "acfa77fe-23d3-4559-9c3f-463f6676ff02",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5185",
   "bill_openstates_id": "04415a0f-6fec-434b-a202-ede080528be0",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5186",
   "bill_openstates_id": "544cf5b2-330d-4cbe-8bfb-f5e1b2e33269",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5193",
   "bill_openstates_id": "3ac41df3-e4ed-4825-bd10-ec45a727c0a8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5194",
   "bill_openstates_id": "ac3b74ad-5be3-411e-9bc7-2df77a4cb012",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5195",
   "bill_openstates_id": "21e7a1d9-db2e-4e62-971e-48449057f6e2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5196",
   "bill_openstates_id": "bf294aba-5212-4103-b8ed-1a03e6b11437",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5197",
   "bill_openstates_id": "47d582bd-f799-4008-8fb8-275856fba361",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5198",
   "bill_openstates_id": "dce631b0-0bef-485e-848a-a1b192d4f13e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5199",
   "bill_openstates_id": "1ad7ba52-a694-4311-b1a9-bd8fb85da1b5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5200",
   "bill_openstates_id": "c0023fba-74b6-4573-9dd4-c67d3adf2c15",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5201",
   "bill_openstates_id": "aefa4203-289a-49a1-9fdf-3c56d0aba5ad",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5202",
   "bill_openstates_id": "cf2af58e-3f54-4ffa-a92f-43eeb53e9da5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5203",
   "bill_openstates_id": "b7e75a5a-0bda-4f17-9993-1eb7b7a4dd18",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5204",
   "bill_openstates_id": "1832c8d6-03f3-4a46-9207-e88568b4c1fb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5205",
   "bill_openstates_id": "7c316ea3-0949-4154-b474-8a564e8b5c80",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5206",
   "bill_openstates_id": "d3cb2866-a538-47b4-b9b4-055717dd7ccf",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5207",
   "bill_openstates_id": "a47a8651-4740-4e2f-a3f2-1e92e8af55a3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5208",
   "bill_openstates_id": "a3ffa426-4f26-40d7-a638-5a4195e422ec",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5209",
   "bill_openstates_id": "94f43ffe-7d6a-44d3-9a55-e2ca3bbba321",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5210",
   "bill_openstates_id": "3ea1e7a4-981c-498b-a4ab-9049f416ad28",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5211",
   "bill_openstates_id": "9f154635-e9b2-4bab-b33a-bdb86fcd857b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5212",
   "bill_openstates_id": "170738dd-548c-47be-be37-ab4f1b7202d2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5213",
   "bill_openstates_id": "c119ab85-272e-4c92-8fe5-a1635e951882",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5214",
   "bill_openstates_id": "65a4764c-144c-46e3-bb43-ff5856976649",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5220",
   "bill_openstates_id": "99c32aa4-a264-4caa-98ca-9fed2a1d7827",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5221",
   "bill_openstates_id": "91597246-0535-4bbe-bc86-6ecf6c40be00",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5223",
   "bill_openstates_id": "14cc7f2e-967d-4a85-b0f8-e3ef95d33d43",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5224",
   "bill_openstates_id": "7364fe96-b16f-4255-b7ef-c57e3764e356",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5225",
   "bill_openstates_id": "057f9ea1-aa13-4aa9-aa88-e9db190c9a35",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5226",
   "bill_openstates_id": "53d35e14-a6c3-47f6-81ec-789504220300",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5232",
   "bill_openstates_id": "e449c0f0-7926-403b-9a5a-ee57c263aaa1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5233",
   "bill_openstates_id": "31e3cc1b-0047-4aa1-8f15-960162d1f77c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5234",
   "bill_openstates_id": "d9164bf0-6d76-4250-b332-b05d7eef15b1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5235",
   "bill_openstates_id": "4d42cb57-9f7e-42db-96eb-379da60b4b98",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5236",
   "bill_openstates_id": "dc787060-dc0c-4b9d-b795-d8b09a94a225",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5237",
   "bill_openstates_id": "186d2068-2490-4f3f-8433-c071b6f1e695",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5238",
   "bill_openstates_id": "78189b09-c583-498d-b8fa-10ab66cf04bd",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5239",
   "bill_openstates_id": "87d49b8f-7b22-4837-a903-bd08379a4d11",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5240",
   "bill_openstates_id": "4d0b6d00-56e1-4139-a5fd-3c7915d39990",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5241",
   "bill_openstates_id": "6f6d1374-82ae-4ed2-8178-2c2383d029f5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5242",
   "bill_openstates_id": "fbe19ad4-a9fd-48d3-9da0-2a67a8f480a8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5249",
   "bill_openstates_id": "6dedf6c3-bab4-4ce9-ad42-0d56fe304d6c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5250",
   "bill_openstates_id": "f3c97455-1f8c-4d89-bb61-c36f84d09b5c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5251",
   "bill_openstates_id": "dc69eeef-371c-46fd-b305-5c7ff85f536e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5252",
   "bill_openstates_id": "704e8986-8259-4d50-a3c2-da6d49fcedfd",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5253",
   "bill_openstates_id": "a560062a-4881-46d7-a402-91a684752dc3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5254",
   "bill_openstates_id": "1dfe8110-a045-4031-aa49-c0dd572c71f0",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5256",
   "bill_openstates_id": "d1477c6f-dce4-4350-8600-4f4c00f09626",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5257",
   "bill_openstates_id": "df39afc8-c9b8-4fc6-9efb-de748e785e22",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5262",
   "bill_openstates_id": "21247481-6f4f-4351-b64a-bddf7362f281",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5263",
   "bill_openstates_id": "e34f842e-6139-4646-b3fd-84155f14a88c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5265",
   "bill_openstates_id": "dc0c5833-c4e5-4481-a68a-38cee6d6d730",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5269",
   "bill_openstates_id": "2000411c-25f4-4a4d-9276-ee99baab25d9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5270",
   "bill_openstates_id": "c305bd79-033d-4f6a-ab2c-19e920208f8a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5281",
   "bill_openstates_id": "8f9703fe-bef0-4658-9e78-fde4b5888131",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5307",
   "bill_openstates_id": "6635a004-64e6-4b85-ab9a-332f92998951",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5309",
   "bill_openstates_id": "03c06017-c52c-4bd5-a5fd-ec09d70a0aa4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5310",
   "bill_openstates_id": "b818cbba-3339-4fe9-b580-e49128f23e09",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5311",
   "bill_openstates_id": "b6136ed3-344e-478b-95c6-29925e3ba730",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5312",
   "bill_openstates_id": "e1aea7d6-205c-4b73-8a17-baec70e964ba",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5313",
   "bill_openstates_id": "251b91a3-20b1-422a-b6a8-7f37cd0e2ac2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5318",
   "bill_openstates_id": "3d08ab83-615a-4b14-b2a9-154b2372b4e5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5319",
   "bill_openstates_id": "db20cbbd-ac4f-4aa8-90d9-03564adf948d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5320",
   "bill_openstates_id": "cc25e991-54f5-4814-aa73-db94128faf71",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5322",
   "bill_openstates_id": "9e8b7acd-7cf1-44e7-9c12-08014dfee7d8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5323",
   "bill_openstates_id": "ae316ae5-7408-4d61-a18e-71869891c56f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5324",
   "bill_openstates_id": "7465b90d-b189-4df7-b863-bcd614cb7521",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5325",
   "bill_openstates_id": "4ce9fc82-0f5f-4e44-81cf-1037a2d251df",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5326",
   "bill_openstates_id": "0f3808bb-e083-444f-bc15-f9db00844483",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5327",
   "bill_openstates_id": "95c6bb65-b0ab-40b1-aa39-74836dad11a1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5328",
   "bill_openstates_id": "dd31815c-2f0e-4e37-868a-0bf6331a0829",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5329",
   "bill_openstates_id": "02828f79-4032-40b6-95d7-4cc16194a8da",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5330",
   "bill_openstates_id": "468d8b4c-7fde-4491-b731-bbaff4a723af",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5331",
   "bill_openstates_id": "3c58962f-45a2-45fb-9a29-7080affa8da5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5336",
   "bill_openstates_id": "e59564e4-9872-40b9-8675-3433715f7a03",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5337",
   "bill_openstates_id": "8114c5be-5e5e-4874-a584-7010dbc5160a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5338",
   "bill_openstates_id": "d9b8e1a8-8a4a-4a72-919d-2ccddd817dc9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5352",
   "bill_openstates_id": "f31eac99-3845-416a-87d4-91cc8fb2fb0e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5353",
   "bill_openstates_id": "c9bc8da2-0d80-4878-9a69-1d815abe862f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5354",
   "bill_openstates_id": "56934aa0-755d-491b-a2b5-2e0deb701fa5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5355",
   "bill_openstates_id": "c121e048-93e5-4849-8f46-1ae92f8b955f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5356",
   "bill_openstates_id": "7d5fad7a-57e1-402c-978c-c4564a840485",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5357",
   "bill_openstates_id": "0249588f-c947-494b-adc1-da9c43cb6973",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5360",
   "bill_openstates_id": "8d8b5e11-a473-4afa-8ad9-3d17df2af423",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5361",
   "bill_openstates_id": "dcbd22d4-0887-41a0-824d-a84c984175e1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5362",
   "bill_openstates_id": "02ec4a31-5217-4a60-854a-ac7c983f2b0a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5366",
   "bill_openstates_id": "bfa151b8-3ef9-4979-96f4-c2760c457e68",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5367",
   "bill_openstates_id": "9926f47e-083c-4166-ab20-17e285e2b08d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5368",
   "bill_openstates_id": "ae819d8d-369d-4e12-a48d-fbb844ad8bb9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5369",
   "bill_openstates_id": "532b042a-5501-45fb-b966-47704f174747",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5370",
   "bill_openstates_id": "97c970fa-5415-4967-84c0-f04066c38f31",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5371",
   "bill_openstates_id": "da4cc187-fcf3-4802-9fe0-353a8eccffc0",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5372",
   "bill_openstates_id": "702f3f4d-e6ef-470e-8aba-36ae75b1e731",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5393",
   "bill_openstates_id": "9c8e1fe2-438b-4900-9e3f-b8a0ae9712cf",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5394",
   "bill_openstates_id": "bf80ed9a-e75c-421c-9b1b-b5089b29c809",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5395",
   "bill_openstates_id": "74c5340e-6c64-43b9-9c87-e851d0337e6b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5396",
   "bill_openstates_id": "3ccbbc33-6e9c-48da-8188-77b4f7d2947d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5397",
   "bill_openstates_id": "ea6a2a83-ae03-4465-9779-bc5bd5e10ad5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5398",
   "bill_openstates_id": "ba6f7b80-8057-4cbd-8b1a-ae8adcde4251",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5413",
   "bill_openstates_id": "4917fb24-4495-4f6d-ac52-25d7e4d714ea",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5422",
   "bill_openstates_id": "88d1f566-3635-424e-864b-a42647b6a406",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5423",
   "bill_openstates_id": "e9ebcd3d-e836-48a5-b835-855bb8184172",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5424",
   "bill_openstates_id": "cdc24ce7-074a-4110-b6ef-cd9b3b1abb68",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5438",
   "bill_openstates_id": "0faf7f5c-1abf-458b-b050-e2b8a9b2e74d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5439",
   "bill_openstates_id": "af107e2d-ba79-4b28-a9a8-72be81f5b717",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5453",
   "bill_openstates_id": "109821d0-6dbe-4a0c-9ed6-c0b20cf04e11",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5454",
   "bill_openstates_id": "d84330e9-3b92-4edc-b4ba-d51717050dc0",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5460",
   "bill_openstates_id": "6ab39a0c-186c-4a9c-8bcf-068b17f9d82b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5466",
   "bill_openstates_id": "21f4b72a-aaf8-43e2-8fe8-d2d433e9d741",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5472",
   "bill_openstates_id": "4e4d3306-9f63-4b9d-8976-1b51d51d1421",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5474",
   "bill_openstates_id": "625fb7cc-04d4-4954-af63-d266a408e7b0",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5479",
   "bill_openstates_id": "28974649-362e-47f0-b2a0-04c2264a91bf",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5480",
   "bill_openstates_id": "d57f4141-01a5-4ded-92af-88ede3b02da8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5482",
   "bill_openstates_id": "e717a93f-4e2f-48e7-9246-70431c05fbc4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5488",
   "bill_openstates_id": "794db877-037d-499f-a31a-8346e986528c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5494",
   "bill_openstates_id": "7b9b8700-c46e-420f-bca9-656019fb9c9f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5505",
   "bill_openstates_id": "cbd21d4a-2304-46fb-ab44-53777c026fbb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5530",
   "bill_openstates_id": "b7f34d55-e00c-4b25-855c-81a7cf52dc7f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5535",
   "bill_openstates_id": "28e2386a-1a25-4c4e-9b44-05797bb5257e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5536",
   "bill_openstates_id": "0b6368ab-7bf8-43f2-805c-98b855466004",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5540",
   "bill_openstates_id": "f82a9833-2b6a-4fe4-9fd2-289e0794944d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5549",
   "bill_openstates_id": "aa3bfc1c-6c84-4f28-90c4-39b64ed5e3f9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5550",
   "bill_openstates_id": "63c630d3-4837-4bb7-94e1-f198524ebc43",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5558",
   "bill_openstates_id": "b486332a-3e90-4421-a0e9-3cd1524b967f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5559",
   "bill_openstates_id": "f867056b-568e-4f0a-884a-a3caf311e708",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5572",
   "bill_openstates_id": "826f8dad-0b68-4da5-ac89-1a11278d3963",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5573",
   "bill_openstates_id": "c04dd678-6203-4f8d-a7fe-0155a0133b16",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5574",
   "bill_openstates_id": "260c21c0-2787-40cd-b9ac-24f7a4cb4821",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5575",
   "bill_openstates_id": "c4ca2e33-1193-460a-a5c5-3b1799671217",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5580",
   "bill_openstates_id": "4aba147a-90d3-452e-ac2d-27e29fe253fc",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5581",
   "bill_openstates_id": "0b2fc690-23ab-41dc-90e9-81587ef76c2e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5589",
   "bill_openstates_id": "23d7bd6c-b957-4f6e-a5ed-c9d3c8887bde",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5591",
   "bill_openstates_id": "ba206415-209a-4376-8137-e059f8ffb1d8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5596",
   "bill_openstates_id": "4bc585b4-1d72-4c39-a021-f11a05bde511",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5617",
   "bill_openstates_id": "a99b248c-785a-4fd7-bf55-33a0fc9b97be",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5618",
   "bill_openstates_id": "e8cd702d-4810-42e3-90eb-7d0c6894e884",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5619",
   "bill_openstates_id": "485c7ab4-112e-45ec-9bc6-ecff7bdb4dbe",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5622",
   "bill_openstates_id": "af278504-c880-4831-8766-e661df3783ca",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5633",
   "bill_openstates_id": "99400115-8159-4a1c-a73c-c6bf2598deef",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5634",
   "bill_openstates_id": "d876a2e2-fccf-4f50-846d-bb3d7865a64e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5635",
   "bill_openstates_id": "4c45402d-12f8-4cc0-b8a2-4804d1228de8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5636",
   "bill_openstates_id": "f50884ee-e014-46a9-a5c9-123be456d778",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5637",
   "bill_openstates_id": "5ae4e65c-dbc4-4485-b648-6ad92212f479",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5638",
   "bill_openstates_id": "c7aa58ba-3a6c-43a7-a446-864635e3d661",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5643",
   "bill_openstates_id": "f65bc855-73bb-4477-9347-d5eea03623b3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5646",
   "bill_openstates_id": "b08d3881-46d7-4ff3-a80d-3ea45e172c3c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5647",
   "bill_openstates_id": "75ee4c06-d0f0-43ed-b1ce-3cccd164c296",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5648",
   "bill_openstates_id": "04421c22-1183-4536-9c23-c2f5259068a0",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5649",
   "bill_openstates_id": "ece4977a-98d4-49f4-a8ef-e36ec13b828f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5650",
   "bill_openstates_id": "da4f0021-6dda-4815-9fb2-a537389c1e08",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5651",
   "bill_openstates_id": "9b464c5d-92e4-4611-91b9-a600a6c75205",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5663",
   "bill_openstates_id": "f28560b6-8cbe-41fd-a21a-87d84e0875e8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5665",
   "bill_openstates_id": "727063b9-eab0-4788-9c9f-6eba6f60055a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5672",
   "bill_openstates_id": "af5d5709-5451-423d-a339-d6119e93e808",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5678",
   "bill_openstates_id": "e1bed7a4-050f-40fd-88f1-9c2ab87731fb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5694",
   "bill_openstates_id": "756f0c8c-4c56-42bc-ae95-1421262d00b1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 59",
   "bill_openstates_id": "a3030296-f46e-46cf-aa32-45e63666131f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 60",
   "bill_openstates_id": "b80f4b67-2a8a-434a-be30-6b8309a12e95",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 61",
   "bill_openstates_id": "33e7686b-477b-4f50-bf7b-66730c6b5f18",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 4364",
   "bill_openstates_id": "5e5d4c0c-7880-4c67-b006-9f0ec7b598a8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 4430",
   "bill_openstates_id": "07c14f51-e425-4f15-bb8b-e0e06472f176",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 4433",
   "bill_openstates_id": "a0c17109-0b57-4f9f-a20c-067b036bbec7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 4435",
   "bill_openstates_id": "3847101a-d64c-4854-9503-a7881a9b2fbb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 4465",
   "bill_openstates_id": "5a0114f9-faa5-459d-92a5-1586cee7e450",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 4471",
   "bill_openstates_id": "27a1fb01-55ef-4816-ab42-e628f22a1e44",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 4489",
   "bill_openstates_id": "348eabb4-f26c-495e-bc7a-4d1b05ba4498",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 4495",
   "bill_openstates_id": "b235d0e1-f593-428c-b196-43b27b1e8935",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 4549",
   "bill_openstates_id": "f85371a2-7691-44e5-bd19-728f776d5439",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 4560",
   "bill_openstates_id": "632e1b55-7bf3-404e-91f9-26c10e21589b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 4602",
   "bill_openstates_id": "a3b5ff6e-2a4e-4951-a2e2-d6c14decb357",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 4625",
   "bill_openstates_id": "4c0283dc-60eb-4a27-a98b-6a4ab56c1d49",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 4638",
   "bill_openstates_id": "e73714af-6704-4d23-b469-f85992ac8042",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 4643",
   "bill_openstates_id": "4a03d993-47f6-4f1b-a832-bd74a52c6ad4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 4645",
   "bill_openstates_id": "b1326b4b-ce2a-499e-9bda-3fb08a28e97e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 4672",
   "bill_openstates_id": "19523ffd-d111-4cce-afad-b84c66d8c2b6",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 4750",
   "bill_openstates_id": "3b6ca39e-ac09-4b59-8671-882e9c9d6bf6",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 4796",
   "bill_openstates_id": "b4fae844-59e5-4786-a14a-9b2b0affe0bf",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 4848",
   "bill_openstates_id": "45314fc6-f5b9-4c4b-b1b9-0904f3123dae",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 4941",
   "bill_openstates_id": "81aebc12-a02e-4758-96ff-e736b51bb96e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5200",
   "bill_openstates_id": "5dcb0e9d-0f4a-4992-8c30-92a196e8a596",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5420",
   "bill_openstates_id": "9eb89d04-9894-46a1-9292-fd7591b367e6",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5458",
   "bill_openstates_id": "14805174-8215-4c10-b869-b03bdc81dfc3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5482",
   "bill_openstates_id": "9eb927e4-6497-4ead-928e-53bbdf4147ee",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5485",
   "bill_openstates_id": "28ebd5a3-f600-4f66-8774-a31e382d11d2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5486",
   "bill_openstates_id": "7d49ccba-8e62-4bef-b2b4-ac9ab258ccb9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5519",
   "bill_openstates_id": "b0a11b8c-b697-4a42-9a10-205e6546fa30",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5573",
   "bill_openstates_id": "c2fb37d9-8504-40b8-9101-6914ac4a80bc",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5574",
   "bill_openstates_id": "906d2222-bfbb-4275-a6aa-103ee9eddc80",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5580",
   "bill_openstates_id": "4cbf8147-7775-4449-88a5-26b4a427aee4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5703",
   "bill_openstates_id": "f64bc3c2-7b54-4e81-b550-e41369690c4a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5719",
   "bill_openstates_id": "42d87e87-6970-42ce-8c2d-ccb3b7dfb542",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5795",
   "bill_openstates_id": "9339fb1c-7a00-47ec-bf7f-a37bee599097",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5796",
   "bill_openstates_id": "a4cbd992-a9ab-4257-938f-90ce9621267c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5838",
   "bill_openstates_id": "45869b66-ed1b-475f-9547-8d5f7041563c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5860",
   "bill_openstates_id": "e0bd0228-41ba-4d9d-a729-7bb91340399d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5923",
   "bill_openstates_id": "4f63ac48-17c6-4312-a06b-77707cca4e6f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5924",
   "bill_openstates_id": "2f2dd9ab-b50a-44db-8395-0f38d1dfc844",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5959",
   "bill_openstates_id": "1197bd56-fb6e-4c44-8d90-4e098692a42d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5962",
   "bill_openstates_id": "d8949b08-6b3a-4d76-b5c0-f37a84235100",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 6009",
   "bill_openstates_id": "408c06fd-d590-424d-a4b5-651019972c30",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 6010",
   "bill_openstates_id": "48238fc9-48dc-4645-9cdc-1809c3a985b2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 6032",
   "bill_openstates_id": "dfe9a761-87fa-4b4f-b03f-0ed70023c10e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 6055",
   "bill_openstates_id": "f96810b4-3408-4ca0-a144-9c752129435a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 6098",
   "bill_openstates_id": "07a6d581-cf55-4fa4-bba0-f7ee6ab72079",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 6099",
   "bill_openstates_id": "3a05727b-666b-4e5c-8ad4-d8483f03f037",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 6108",
   "bill_openstates_id": "cbe0eea2-934b-4a2c-a924-6f2d2735f779",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 6109",
   "bill_openstates_id": "e8fd2fc2-cd64-4d07-ae7d-a2a574b3ea2d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 6124",
   "bill_openstates_id": "530fe30a-07c9-42de-95ab-7f921b206458",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 6128",
   "bill_openstates_id": "a2feb9f0-6746-4aea-b47e-64b248ab9d5c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 6135",
   "bill_openstates_id": "559e899e-19bc-4d29-802f-d7700dd14782",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 6174",
   "bill_openstates_id": "898ed595-de3e-4657-9c41-e8a80ef02ea7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 6323",
   "bill_openstates_id": "75c2d42f-4ab0-4279-bb82-770df51cc4eb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 6341",
   "bill_openstates_id": "a731cb84-d13d-4525-b4a2-11b797a101b8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 6344",
   "bill_openstates_id": "42cf6265-2f86-4212-acf1-99f4f38dc7cd",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 6348",
   "bill_openstates_id": "782b9a6f-dab7-4e7e-a6a9-785699c47854",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 16",
   "bill_openstates_id": "33b8f585-a976-4cb1-b61c-7a3302689272",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 17",
   "bill_openstates_id": "1dd92f9a-1f96-4b47-91e5-fbc574d6a6ef",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2506",
   "bill_openstates_id": "02c5ad14-91ba-4f71-b742-5b6ea0240de8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2512",
   "bill_openstates_id": "ed4d5049-1cce-49ca-9ce4-e6bfc019d7b5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2514",
   "bill_openstates_id": "5702f8bb-73b7-40bb-8b50-6516fba55009",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2519",
   "bill_openstates_id": "464f0870-455b-4b35-a6be-a201403a306a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2520",
   "bill_openstates_id": "51bca209-08ca-477c-8330-2568af5ebccb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2523",
   "bill_openstates_id": "f56be77c-1b6a-415d-9e0b-fe8c0e1aa619",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2539",
   "bill_openstates_id": "a108f03c-d6e6-4f71-b6c3-75e18b84e776",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2567",
   "bill_openstates_id": "c4886c8f-0167-4082-a201-8bf0b48e0320",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2568",
   "bill_openstates_id": "1f5dd541-143b-440e-8e5f-3a59764a2c0a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2572",
   "bill_openstates_id": "a24a949a-9c58-404d-96bc-8ee9cbeb957f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2597",
   "bill_openstates_id": "662ec65d-c939-4e47-8c03-031ba4bade87",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2598",
   "bill_openstates_id": "5807ce1d-bbda-4084-9d24-60ec0b85f2c6",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2601",
   "bill_openstates_id": "f1896cfd-0d95-496a-a4f0-7442d3a241ac",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2604",
   "bill_openstates_id": "422aec63-7438-421c-bd5d-f228dc6aa258",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2618",
   "bill_openstates_id": "16a1a7ff-de18-4f80-8eff-9b65aa5175e7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2621",
   "bill_openstates_id": "f12eeb1a-f051-4502-8476-5079571956bb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2634",
   "bill_openstates_id": "619c84d7-3905-4743-885b-7d3156b18dc6",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2650",
   "bill_openstates_id": "96a31184-89e3-4a6d-862c-aec5e6d959cd",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2656",
   "bill_openstates_id": "f17a442e-832e-4811-b26e-3e5febd7bcaa",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2658",
   "bill_openstates_id": "0dfa6a09-eca0-4ee7-a236-05972ba28dc2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2667",
   "bill_openstates_id": "d8742a7d-6d10-4156-b09d-dd886851d7c5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2669",
   "bill_openstates_id": "0389bd7f-1e7c-4e54-95ce-3e5efe765731",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2673",
   "bill_openstates_id": "7e96ba03-47dc-48b3-8235-3c88c28e25c3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2674",
   "bill_openstates_id": "897e20e6-b394-42fc-a812-9633176a0749",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2677",
   "bill_openstates_id": "e9366471-64b0-4c24-bb91-a398a61a0194",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2687",
   "bill_openstates_id": "8f49620b-bdbb-4e53-abf6-1f291ccc0135",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2693",
   "bill_openstates_id": "a1861865-fcef-43d5-84a9-c828f52e56cf",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2697",
   "bill_openstates_id": "42859c53-d74c-4dc8-a63f-195512d28ff3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2698",
   "bill_openstates_id": "a7353481-8c3e-4001-9c6b-092837ce6838",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2699",
   "bill_openstates_id": "b0368640-e887-4c8e-b354-768e4ff56034",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2707",
   "bill_openstates_id": "74262cb7-c27d-4838-a7fd-536fa59ee3a8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2717",
   "bill_openstates_id": "83a93654-f512-4606-bfb7-6c088f5086d0",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2718",
   "bill_openstates_id": "cbd30f5f-1cb2-443b-bd36-96c3a6c8aaaa",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2719",
   "bill_openstates_id": "85d8fe52-d3c5-4350-b7e6-1927f571cb0f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2722",
   "bill_openstates_id": "fc09d794-f0a0-4d19-a62c-6a5038460fe3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2723",
   "bill_openstates_id": "75fb642d-6ab5-4bf5-8a9e-37660355e31c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2724",
   "bill_openstates_id": "e5e70dab-3d43-496b-85bf-cc6656efc6e1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2727",
   "bill_openstates_id": "52f8794c-9c10-4d1c-8204-e9ff770562b8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2728",
   "bill_openstates_id": "05ae84dc-da4c-44e1-87ea-5e8a8f92a8d9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2733",
   "bill_openstates_id": "d6e674b0-1580-4217-9414-341a989300bf",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2734",
   "bill_openstates_id": "258b1efd-63f1-4bd0-a8ff-29fe657fdb37",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2747",
   "bill_openstates_id": "c0c5bea2-53cd-4522-8cba-1d00a8281788",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2748",
   "bill_openstates_id": "7ef35133-d2bb-4a0b-83c7-fd96b4e8a178",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2749",
   "bill_openstates_id": "b113696c-ab40-4a14-afe1-858a0d4ff5ac",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2754",
   "bill_openstates_id": "262ce172-2f0b-4ae2-bbcf-2319f4dc07af",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2757",
   "bill_openstates_id": "7b96c9c4-9514-4a56-ad37-de1c1e2ce101",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2758",
   "bill_openstates_id": "5b035be4-6779-4342-9ac7-07256cebaafa",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2759",
   "bill_openstates_id": "8d4222b3-b192-4f1b-bfd8-82441f26024e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2760",
   "bill_openstates_id": "7080d17b-7b58-49f2-9fc1-c682dfd63d8a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2765",
   "bill_openstates_id": "e85a57da-bc72-4e61-b6c1-7e62caffddc5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2766",
   "bill_openstates_id": "8ff559c2-0797-4b4e-977c-282c2b63380d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2767",
   "bill_openstates_id": "edccd5b4-38b7-40da-ba28-3a968ad805aa",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2768",
   "bill_openstates_id": "a8af692c-a506-49f7-b1be-b634a2c3d7bd",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2769",
   "bill_openstates_id": "74c0e948-470f-477e-b972-30c08bda5b54",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2770",
   "bill_openstates_id": "0b8a9595-deaa-478b-be24-6023b71a1d3d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2771",
   "bill_openstates_id": "87dfdd46-7f5d-42d9-b3c8-280cfba93680",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2772",
   "bill_openstates_id": "251fef0a-64dc-4010-92c5-37c00a4413f3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2773",
   "bill_openstates_id": "47701442-e1c4-45a7-9555-2a91c9a8c140",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2774",
   "bill_openstates_id": "4c053821-b29b-4a92-b863-e00187d69c80",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2775",
   "bill_openstates_id": "c68a99fe-677e-4d38-8e32-513f6af7fe7d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2776",
   "bill_openstates_id": "e3dc6ece-fe8d-4587-baf9-8feb327289de",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2777",
   "bill_openstates_id": "e189c496-baae-47b2-b02c-b5a1cc53dafc",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2778",
   "bill_openstates_id": "02232f53-5192-4347-b807-d1fb960223e1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2781",
   "bill_openstates_id": "8e1306ed-5115-4c65-8f13-d00a9793940e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2782",
   "bill_openstates_id": "a864cb7d-5db1-418d-ae28-207cf0cfd2ee",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2783",
   "bill_openstates_id": "2862e0e0-2a7c-4a33-bdb3-c3e8a7a0675b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2784",
   "bill_openstates_id": "005052c9-ea26-455e-bd40-a3e5dd8a252b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2785",
   "bill_openstates_id": "a42adcea-0271-4b97-8259-8a3f213cf973",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2786",
   "bill_openstates_id": "bfe06339-4696-4e5e-8fb6-bda34ed7aead",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2787",
   "bill_openstates_id": "48702e74-5925-44ae-9670-c4a553944816",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2788",
   "bill_openstates_id": "0469694c-09c6-4890-8042-0f5c1ff24bcd",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2790",
   "bill_openstates_id": "520c4f62-7340-43b7-a693-920d05014f27",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2791",
   "bill_openstates_id": "bf3e30c9-95a3-425d-83c3-8d9358bf0956",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2792",
   "bill_openstates_id": "ca72190d-8998-43c8-af13-676179d96ed7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2793",
   "bill_openstates_id": "8d30ae36-5190-4a2b-b33b-cdfe029fe4b1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2794",
   "bill_openstates_id": "c8c58410-f1b0-4874-82ce-c5fce0310fb3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2795",
   "bill_openstates_id": "c098f632-a698-4d9b-92c4-a799a72a9675",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2796",
   "bill_openstates_id": "51e67645-bde4-4981-a84e-9acc9f7a31f6",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2797",
   "bill_openstates_id": "2adb3574-6c2d-46a3-8a7e-3bac86867f65",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2798",
   "bill_openstates_id": "663f764d-3a5a-4234-8e2a-11e88299b780",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2804",
   "bill_openstates_id": "eb78d75c-4141-4771-b166-04390ccaf694",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2805",
   "bill_openstates_id": "e7072a9c-e11d-4fbc-a18b-c0aaee0645b7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2806",
   "bill_openstates_id": "27fee3f7-15f0-48b1-aecf-f4fa0264332b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2807",
   "bill_openstates_id": "9bd47d93-383d-46db-877b-7546e94dea36",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2809",
   "bill_openstates_id": "fc84a88c-f930-44fb-a3bf-e29e307a48d8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2810",
   "bill_openstates_id": "de84c307-7a20-40ae-8f7f-7e02b3686cca",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2811",
   "bill_openstates_id": "31a5d7f5-13e5-4717-a226-875140b7af73",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2812",
   "bill_openstates_id": "dccad244-788e-4841-84e9-7db24ce425da",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2813",
   "bill_openstates_id": "8b87f257-7ae7-4ca2-8ad1-725145b51e50",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2814",
   "bill_openstates_id": "68e45671-aa4a-45eb-9ef9-8dfb9530495a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2815",
   "bill_openstates_id": "8a114110-ac67-487b-8562-b438394c5482",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2817",
   "bill_openstates_id": "3dec1af9-b1c5-4092-92a9-d808efd47829",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2824",
   "bill_openstates_id": "d67183a9-9ab8-4006-84e9-2f2b05f4aff6",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2837",
   "bill_openstates_id": "0941e0a8-3bc3-4fd7-a973-47463c3bc2ce",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2838",
   "bill_openstates_id": "239062af-aafc-40dc-899f-e02e1dde787d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2839",
   "bill_openstates_id": "addd3208-46c4-49ef-a79b-c693c5989ee4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2840",
   "bill_openstates_id": "8e83668f-786f-41d3-9cce-e944b22dc970",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2841",
   "bill_openstates_id": "14c29abc-d969-4772-ba23-b096314df42f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2842",
   "bill_openstates_id": "cf5d9d0e-43cf-4011-81fc-c01dc8049335",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2843",
   "bill_openstates_id": "e1beb979-f501-4846-8297-f1e2f01f1531",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2844",
   "bill_openstates_id": "89211b11-0741-45be-b70d-e961487a7d99",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2845",
   "bill_openstates_id": "6e3ec44e-789e-4863-86da-e0c014dbbc5c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2846",
   "bill_openstates_id": "ce49a210-1407-41a3-901e-ffd9109f9822",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2847",
   "bill_openstates_id": "30854bfd-4990-458d-8898-caa498d3188c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2848",
   "bill_openstates_id": "66b3a5a1-6d12-47ec-b2f8-8522af175633",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2849",
   "bill_openstates_id": "9379b449-0e43-46be-b07b-e6016a2a20a9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2850",
   "bill_openstates_id": "1414b685-3f78-473f-b70b-32d2ba61bedc",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2860",
   "bill_openstates_id": "6f43e225-09d1-44b9-8ebb-a62232ab6161",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2871",
   "bill_openstates_id": "3b0705ab-080c-411f-ae35-111f2903054e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2885",
   "bill_openstates_id": "4405e283-4ef9-4036-b5c3-79ce5c2e5cf3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2886",
   "bill_openstates_id": "540022b1-66cd-4d83-862c-4f88dd91e457",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2887",
   "bill_openstates_id": "c222b145-3ecc-45ea-adf8-48cc9a529743",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2888",
   "bill_openstates_id": "dc01415e-8dcb-47a1-87c0-e729081ea62d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2889",
   "bill_openstates_id": "0c4d456d-a01e-41f0-adb5-a2cb7b563ba5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2890",
   "bill_openstates_id": "0a4511a4-3a88-4a8f-b455-e33ef78de0d2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2891",
   "bill_openstates_id": "34a11527-d2f9-4eb3-a713-9a4bc75cb8db",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2892",
   "bill_openstates_id": "b31dbfac-67c9-4153-b288-f390662f1a9f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2893",
   "bill_openstates_id": "6ee8c5f7-0a28-4a09-80fb-b335808eae9d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2904",
   "bill_openstates_id": "11770643-9020-463e-854a-81ca1d71e1ce",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2906",
   "bill_openstates_id": "74d431f4-fef1-4fc3-a831-5b34ebc8a8b8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2909",
   "bill_openstates_id": "ccb6cd2d-8631-412a-8737-e51df4eec46b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2910",
   "bill_openstates_id": "1ceae5bf-d092-472c-bd5d-0782be38a891",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2912",
   "bill_openstates_id": "c43c261d-6ac1-4731-8647-177a78768919",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2923",
   "bill_openstates_id": "d4ce9371-21ad-403a-8e4f-48d9bb5bf0e1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2924",
   "bill_openstates_id": "19adf36f-5800-4ee7-86ae-799fa4d1fa3a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2926",
   "bill_openstates_id": "d01b5b44-4586-4efb-b873-e76ff7536552",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2929",
   "bill_openstates_id": "45079e9f-c4e4-4bbc-8ed3-01af882ad54e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2930",
   "bill_openstates_id": "165d42db-dd37-4172-91ef-21f9e80e1b81",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2931",
   "bill_openstates_id": "8c3147e0-fca0-495f-9aa2-84b4528f6de3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2932",
   "bill_openstates_id": "ca7cbafe-ffe1-4a4e-949f-20ed21e88288",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2934",
   "bill_openstates_id": "33d12449-dfa3-45d6-b432-3f0dd3486eae",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2940",
   "bill_openstates_id": "4e6bb5ad-bd21-46a9-854e-c5d12a650ed1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2941",
   "bill_openstates_id": "5426ac66-41ae-4bf1-882a-9975138e5de8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2948",
   "bill_openstates_id": "6cfc1a64-de24-4fc8-ac6e-222c071ec784",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2949",
   "bill_openstates_id": "b89290ff-aec1-44ae-9620-5382d5b25eae",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2950",
   "bill_openstates_id": "44720bcb-249f-4e0b-a33f-50ddd4e0584d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2952",
   "bill_openstates_id": "c638a3bd-e2a6-4589-ba6d-9e01faaa5114",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2953",
   "bill_openstates_id": "cf3ff12e-2a13-45e3-8b4b-f9b00b909f9f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2954",
   "bill_openstates_id": "e934cc13-6fc0-42dc-90e2-7fd0f2d2a12a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2962",
   "bill_openstates_id": "29532df7-7f4a-443a-9907-75b8fd9ebcac",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2964",
   "bill_openstates_id": "91a8e7bd-0d6b-423d-8bf2-f4c9de761484",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2970",
   "bill_openstates_id": "943c1728-db7a-456d-94c9-3c8e6566d428",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2971",
   "bill_openstates_id": "50b82380-e5cf-4a96-88a1-7ee711dab845",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2972",
   "bill_openstates_id": "c75662de-6479-4f8a-abc6-00f198b6ac7e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2977",
   "bill_openstates_id": "bbf7dfb6-57e8-4b95-87cf-8155838ac69b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2979",
   "bill_openstates_id": "75dd1bbb-d81e-43f1-8b85-219dabbd7ce5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2984",
   "bill_openstates_id": "69ea5e53-c60e-4d38-899a-d8c7e438e690",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2985",
   "bill_openstates_id": "a49caf1c-c961-4e40-af38-dfe575b70f50",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2986",
   "bill_openstates_id": "94f16d7c-8eb1-4912-b887-b860173b59bd",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2989",
   "bill_openstates_id": "312363d2-520d-49d9-a0dc-c98bb829c494",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2990",
   "bill_openstates_id": "a95379f4-eb7d-4555-b286-3a0e61d29c93",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2993",
   "bill_openstates_id": "5fdb2a89-4b85-4902-bf6f-ca7c74a971e0",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2995",
   "bill_openstates_id": "336938bb-24ef-4450-b8a8-95fe02a3776d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2996",
   "bill_openstates_id": "e30d9c3d-ccd3-457a-99dd-fc1b29a2c573",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3",
   "bill_openstates_id": "46013533-8ad7-48b9-bebe-0273c7b633ea",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3002",
   "bill_openstates_id": "be1fc401-b014-42f2-9d78-611ae6f14cf3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3003",
   "bill_openstates_id": "032162b1-9ab9-4c44-a48d-cd5a1e111294",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3006",
   "bill_openstates_id": "570f30ab-f9dd-48b8-89fa-3405268720f1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3007",
   "bill_openstates_id": "6191dcbc-59cd-406d-b3b7-219a075331e1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3009",
   "bill_openstates_id": "6dc1e06d-554d-4908-ad93-16574dc62422",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3012",
   "bill_openstates_id": "3f1debd3-d131-48b0-9796-59f43e3677b2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3013",
   "bill_openstates_id": "ac7e96a1-0c9d-4de7-9af0-6fadb600b366",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3019",
   "bill_openstates_id": "f57604aa-5908-4b59-92fc-bea072074f09",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3020",
   "bill_openstates_id": "a51f018f-afc2-4d4d-b468-c14bc2c4575f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3023",
   "bill_openstates_id": "a67401a0-90fb-4141-87d3-992ee7cbd32c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3024",
   "bill_openstates_id": "7dfefad1-f87a-4c9d-9807-427886e91dd6",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3025",
   "bill_openstates_id": "51614349-71fd-4fef-a767-50357c8a7eee",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3030",
   "bill_openstates_id": "48ea6b51-04ad-4d18-8c08-20a600f2fbc9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3032",
   "bill_openstates_id": "57c66e70-4ec7-405d-9012-8a8ee286c56a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3035",
   "bill_openstates_id": "34c96cb5-5e87-4864-a92a-396268d127ac",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3037",
   "bill_openstates_id": "d352299e-8513-4e8e-a90d-61dd7863935b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3038",
   "bill_openstates_id": "f8c7d357-2fbf-4241-a456-2dae4d5c7d21",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3039",
   "bill_openstates_id": "393ab3f5-4d3f-4928-851c-14b7f371bd72",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3041",
   "bill_openstates_id": "efa8870d-cfb8-4da0-a035-5db323d89225",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3047",
   "bill_openstates_id": "96f8cc0d-6973-42c3-b46e-12eaa3324f89",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3049",
   "bill_openstates_id": "74a1d7a3-4e74-406f-958e-0bcc93caecf4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3053",
   "bill_openstates_id": "61b0cf43-d4bd-4534-b43c-8b967202d66a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3058",
   "bill_openstates_id": "f29f4b86-2682-46f5-aaed-253095eb5416",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3059",
   "bill_openstates_id": "7a6af978-ea67-45c0-ac49-b88341243d89",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3060",
   "bill_openstates_id": "06b16e36-7b39-4971-a1b2-5a162ac73850",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3063",
   "bill_openstates_id": "803a0e67-4a76-4d5c-a633-cf8e60373b73",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3067",
   "bill_openstates_id": "4b55a272-e7d6-47ad-9fc1-ec4f0c2f87f6",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3072",
   "bill_openstates_id": "b47a3de0-e349-487f-bd43-7f26d388f7c1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3078",
   "bill_openstates_id": "238a4187-6174-48c9-9462-8254c027856e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3079",
   "bill_openstates_id": "c340b573-7829-402d-b835-b578ac798afe",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3080",
   "bill_openstates_id": "e87a89a2-c640-4be2-8c05-3cd30cf9e17f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3081",
   "bill_openstates_id": "91d16460-5701-4bba-8cb4-b4d1dc4861a8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3083",
   "bill_openstates_id": "c66b7c4d-84a8-4cc2-af0d-591a3fc81224",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3085",
   "bill_openstates_id": "1b443ce9-0fbc-4d7b-af20-b09ccd5832f6",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3086",
   "bill_openstates_id": "c285f6f7-36f8-4992-907c-e455c939b132",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3101",
   "bill_openstates_id": "271484d0-45fe-44b6-accf-48a475480f3f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3102",
   "bill_openstates_id": "d7a365d6-ad65-46bb-ad4f-fc8f9b0f8804",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3103",
   "bill_openstates_id": "b9281f85-c175-4ef6-bef6-4539cf1247ff",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3105",
   "bill_openstates_id": "7c5473db-0378-43b4-abd7-f364ffc2a936",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3109",
   "bill_openstates_id": "653aa10d-f607-4703-8e24-e5d6855aaef5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3113",
   "bill_openstates_id": "62953f56-0ea7-4c23-b37b-fc95a6c0e703",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3114",
   "bill_openstates_id": "5e0fb0d8-b4f5-4ba1-a5d7-92286ce5cbda",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3115",
   "bill_openstates_id": "b4e3af08-33a8-4f12-9740-bbb9b095c9e2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3123",
   "bill_openstates_id": "3b2d07ee-8613-4613-84e8-bd2293dcc6d7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3124",
   "bill_openstates_id": "eb4d16f2-391e-45f6-b5f9-7aedc80109dd",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3126",
   "bill_openstates_id": "99a8a4a6-806e-4f1b-8719-563ebbbccb97",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3127",
   "bill_openstates_id": "5a0c4936-b743-483c-ba59-e169c8af5105",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3129",
   "bill_openstates_id": "daa163d4-4dc2-4585-8179-a3747c126cb4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3130",
   "bill_openstates_id": "b7756e0c-67ea-43c9-b179-6a34d9e9db46",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3135",
   "bill_openstates_id": "fe708f24-b3dc-4a40-9172-d2a4df6b6031",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3136",
   "bill_openstates_id": "ac5fb4f0-e898-47ad-b3c9-c860762cbea3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3140",
   "bill_openstates_id": "0f4e30ee-1a1c-4a03-bdb6-276fbceb7ef9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3146",
   "bill_openstates_id": "8a6d4431-14fc-4556-be28-06531976c375",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3149",
   "bill_openstates_id": "e13f911a-44d4-4fe6-ba5c-35268379a55b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3151",
   "bill_openstates_id": "68282c38-e3df-4c67-9e3a-18a19939d65d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3156",
   "bill_openstates_id": "d0b706ec-f46e-4a77-85c3-a944b2e5de9e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3163",
   "bill_openstates_id": "666ab623-82f4-422d-8791-488138d57d12",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3167",
   "bill_openstates_id": "c014c8de-db19-4e81-ab63-57799cc22702",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3170",
   "bill_openstates_id": "c921bda4-8bd7-4046-b1fd-bb7348b9ec70",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3171",
   "bill_openstates_id": "44ca3fc6-7e93-44b7-8f13-b1b1f93b7b08",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3172",
   "bill_openstates_id": "89183edb-4704-43e2-825b-91fd8adfef72",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3173",
   "bill_openstates_id": "a134c26c-e3a0-4fd2-bfe5-be1a96b9f20f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3174",
   "bill_openstates_id": "3e46d04c-1800-47a6-ab9e-b6abe30d097f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3176",
   "bill_openstates_id": "9ea67611-3aa3-4f2c-b673-52df87c02a22",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3177",
   "bill_openstates_id": "a349d604-ffda-4e87-ae08-b71818500895",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3183",
   "bill_openstates_id": "3572621d-067b-4bd9-80b7-0325559b564c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3184",
   "bill_openstates_id": "fb0f8bdc-98ed-49d8-8a82-6cdb30613524",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3185",
   "bill_openstates_id": "a18ee688-bcea-4401-a595-aed133715cd0",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3191",
   "bill_openstates_id": "953d82c0-d0ef-4013-8b82-6d64994c07e8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3192",
   "bill_openstates_id": "9d692078-3287-4c54-89a5-056005dc53af",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3194",
   "bill_openstates_id": "853e215d-028f-4af5-b76a-0c1e8306edb8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3195",
   "bill_openstates_id": "9e851ab8-c452-4ab1-a688-4f74f92d9ac4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3196",
   "bill_openstates_id": "a2fe6113-8941-4bd5-9d19-3ca1bafa0962",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3199",
   "bill_openstates_id": "b1cdb926-0114-4cbc-908d-64078d442fd5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3200",
   "bill_openstates_id": "b4a26cb8-076a-4634-82cf-e394ecddc171",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3202",
   "bill_openstates_id": "d6ce7177-7937-4842-800b-a76c816aedd1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3203",
   "bill_openstates_id": "9dde2945-4e1b-4f84-a35f-f9d81a80cee0",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3204",
   "bill_openstates_id": "3e1cda85-5cef-460d-865d-33e3e0187747",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3205",
   "bill_openstates_id": "03e77519-386d-4a12-8e95-7826ae86ed23",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3206",
   "bill_openstates_id": "02a2d904-42a9-482e-9c64-d7579d1b1b12",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3207",
   "bill_openstates_id": "b28bb2fb-29b4-4c03-beca-df55305db5a9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3208",
   "bill_openstates_id": "ac557e8f-0f01-473d-a33e-26a14f670297",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3209",
   "bill_openstates_id": "12002752-6bdc-4c32-ae4b-60233a8c4e85",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3210",
   "bill_openstates_id": "4e09b1a8-cba6-43c4-a22a-ba183f3a41db",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3211",
   "bill_openstates_id": "4bfc846f-9f2e-48ef-9825-5583ccefe158",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3212",
   "bill_openstates_id": "b454b0b5-4e5a-41d6-b550-797be2c89d53",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3213",
   "bill_openstates_id": "28511d30-a16b-4fe4-95fd-31b40ce6da10",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3214",
   "bill_openstates_id": "1ee1b5a7-666b-4920-8b66-36a759b9afdb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3215",
   "bill_openstates_id": "96938232-5d85-4ce8-a756-a610fec8887a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3216",
   "bill_openstates_id": "89c06390-8986-498f-bc46-f756094d8586",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3217",
   "bill_openstates_id": "05d47a86-e3b7-4bbc-853b-115cf27a7149",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3218",
   "bill_openstates_id": "f0c4c0b9-68d6-4542-8976-10da72f1429c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3219",
   "bill_openstates_id": "5ca6c6ac-4433-4e57-aa4c-33075795aabb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3220",
   "bill_openstates_id": "8c5bce85-7fec-44d4-8ebc-0f053207e318",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3221",
   "bill_openstates_id": "38e4b202-7131-4189-82df-10a5a847a364",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3222",
   "bill_openstates_id": "a9bd2e53-8e5f-4203-9d0e-f1701d6a85e1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3223",
   "bill_openstates_id": "769b4c39-e27d-4708-b406-ff32a8741eb2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3224",
   "bill_openstates_id": "3ed1b944-c810-4600-b256-21008db43a58",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3225",
   "bill_openstates_id": "93cdfe86-58cf-43f7-864b-39466858b116",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3226",
   "bill_openstates_id": "01620a41-0536-42b9-8d55-be5a2298e550",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3227",
   "bill_openstates_id": "dc1946d6-6d4c-41d6-bd99-aaefa4236e8e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3231",
   "bill_openstates_id": "56edded6-d829-4ad0-9054-688490cc5716",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3233",
   "bill_openstates_id": "f336e7f3-d012-4d11-a6fd-240dd9f029cc",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3238",
   "bill_openstates_id": "b26bfa41-2a1c-4e0a-871a-2b7aad83364d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3241",
   "bill_openstates_id": "f8ce13af-9ee6-40e1-82b5-852b686c300e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3242",
   "bill_openstates_id": "cf8894fc-56cf-45ea-a1d5-6a9e2c5df912",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3243",
   "bill_openstates_id": "c48b0879-8c88-492c-ba27-6107ec063b0c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3244",
   "bill_openstates_id": "a0501873-1b52-4325-9ab1-97225b30c0af",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3245",
   "bill_openstates_id": "866e9d36-fd58-4fbc-a78f-a7016ac1c15c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3246",
   "bill_openstates_id": "cd8a7652-e9a7-4a97-a3d9-88cf237c94aa",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3251",
   "bill_openstates_id": "7a266003-5f6f-43be-97ea-720b1a860401",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3252",
   "bill_openstates_id": "3ee2db09-707c-4fb2-af7a-29be9678c91d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3256",
   "bill_openstates_id": "036cb88f-f594-4405-9d43-ea7fd970893b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3257",
   "bill_openstates_id": "f12dceac-5c1c-4db0-bc45-2328da5dcef5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3258",
   "bill_openstates_id": "2549e320-a329-4944-9642-453bbeed2a90",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3259",
   "bill_openstates_id": "252d71f9-dd66-4255-acc7-1ebbb5d314a6",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3260",
   "bill_openstates_id": "7947ec15-9ab0-4443-b267-4f2a3c3f30f5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3264",
   "bill_openstates_id": "c10c231d-1c4e-4345-acf2-7943318b9115",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3265",
   "bill_openstates_id": "e38569c5-3ed6-42cb-927e-fee87427c1f0",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3270",
   "bill_openstates_id": "84de9703-2f91-4a01-91cb-03dcbe1f27e8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3271",
   "bill_openstates_id": "cf3fc908-7070-4ad9-b674-3cc8b123137f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3272",
   "bill_openstates_id": "471832f1-5e06-46b1-a1af-659396fe8575",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3274",
   "bill_openstates_id": "09203c40-0281-478f-bb65-53cbb8248825",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3276",
   "bill_openstates_id": "ab4b756a-4de2-49d1-9108-a44b42d7ef0a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3277",
   "bill_openstates_id": "863ca4d7-26c4-4bbe-ba7e-563078c728ea",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3284",
   "bill_openstates_id": "a65dfbeb-7bf2-49b3-94f7-89db3bf842c9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3285",
   "bill_openstates_id": "97e08858-9f9f-4b7b-b700-f422b44db919",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3289",
   "bill_openstates_id": "853dbbdf-9e08-407c-849d-9430440e60a4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3291",
   "bill_openstates_id": "51056a81-d9d4-481e-b4a1-8e659dda7251",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 4",
   "bill_openstates_id": "388ce938-550c-4c9e-b7c4-4b01b3a8f17b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 5",
   "bill_openstates_id": "0ed4d9e1-a1a9-493e-9fba-c1492c2c2894",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 153",
   "bill_openstates_id": "5b20f3f7-b76b-4c2a-94aa-1918770d689f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 21",
   "bill_openstates_id": "d82a5297-5dc3-40d8-a095-0459fb71a7ce",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2622",
   "bill_openstates_id": "5b488e62-8e66-49d0-860b-213e91020e67",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2630",
   "bill_openstates_id": "34a64b52-b9fe-40bf-a4be-af87cdb67b60",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2635",
   "bill_openstates_id": "966a6820-7609-476d-911c-f267f9df39f5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2645",
   "bill_openstates_id": "7cf7edc2-7f84-4f2e-9671-b33240d34d17",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2646",
   "bill_openstates_id": "90dd7723-11f2-4a0f-b4f3-ffaade46ff27",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2649",
   "bill_openstates_id": "8f9cbad7-7aa3-4740-9994-2e92105ea21b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2653",
   "bill_openstates_id": "1cbc9ff8-2665-4462-b38e-4f853f264ddc",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2654",
   "bill_openstates_id": "a448374b-5a00-4587-bc60-a60b929d30f1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2703",
   "bill_openstates_id": "64bc1d81-b4f7-48d8-b6c9-e337ee4de1be",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2709",
   "bill_openstates_id": "a9349973-648d-4f17-99d3-fd8378863253",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2720",
   "bill_openstates_id": "b61e222e-1365-497d-acc1-c336244cccab",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2738",
   "bill_openstates_id": "da04b899-1328-4434-baed-01cdd28b90e4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2757",
   "bill_openstates_id": "7cd8c3c9-cbd1-4ef2-86ca-cd0668442bf3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2760",
   "bill_openstates_id": "53c5ecff-f79d-4772-91c9-b0b872e66167",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2770",
   "bill_openstates_id": "c72deaf5-e79a-4113-b8f7-f52304d6dacb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2785",
   "bill_openstates_id": "32986975-4821-4945-bfc5-e30363f33d3e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2802",
   "bill_openstates_id": "b6cb8878-b0a8-427b-a299-07fca2ebf538",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2810",
   "bill_openstates_id": "35e29f36-e3cd-4f4d-9470-9344350236ca",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2811",
   "bill_openstates_id": "8f9a0fe3-176f-4d50-9128-a85fe201fc8b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2822",
   "bill_openstates_id": "0cd6f8b5-295e-4eca-8f64-4c702e6c8d0a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2844",
   "bill_openstates_id": "9cd391c9-eba5-4381-b0f5-50ca5a36ea6f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2859",
   "bill_openstates_id": "56ba6d55-c981-4ccb-80a6-cb05a68e1700",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2869",
   "bill_openstates_id": "c587c8cc-30e2-4b31-9c32-ac88b08ac32d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2873",
   "bill_openstates_id": "8ad4b36a-3911-4ab4-a19f-eb1e89211b86",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2884",
   "bill_openstates_id": "a1503144-7ad9-45c9-adfc-e180637f8848",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2886",
   "bill_openstates_id": "e3e7ef43-ead1-4d44-9e63-1dac76988cca",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2891",
   "bill_openstates_id": "849e2cb4-58fd-4bb9-990d-afd4ca18d01a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 293",
   "bill_openstates_id": "9a32ae66-7428-4b9d-91db-163cfd258d5f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2941",
   "bill_openstates_id": "6222e2b7-ef3a-4ad8-855f-774491d66da8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2942",
   "bill_openstates_id": "eebb9a65-dcfd-4948-b2b8-fcb706bebe58",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2967",
   "bill_openstates_id": "5ef4f3e2-f42e-4037-b964-26da1f43ced4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2970",
   "bill_openstates_id": "b1b120ce-7ff6-4d9c-b310-3b15ad86df3d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2988",
   "bill_openstates_id": "4aa2547f-1509-47cc-b0c0-f09f7919c1d9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2995",
   "bill_openstates_id": "b9df481e-6df5-4e70-a879-8fddff13f8fd",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3008",
   "bill_openstates_id": "42554602-f3bf-48e1-9c6a-3d29b729fe15",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3014",
   "bill_openstates_id": "d63bd661-9c74-4162-812e-674a2b7ee47b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3044",
   "bill_openstates_id": "09dfc0f9-3c16-4afa-9d59-d754292d348f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3049",
   "bill_openstates_id": "488a1133-1c62-4684-9b3f-2049d7377f46",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3070",
   "bill_openstates_id": "dd0b0963-0681-4dc8-833f-16151ce8351d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3074",
   "bill_openstates_id": "cc9fd480-e0e8-4bf4-8332-6456451a8ab7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3089",
   "bill_openstates_id": "25b6f844-bc03-48d1-a64f-4241a7eed5b1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3095",
   "bill_openstates_id": "1bf630d6-cdf7-45f8-b650-84048cd8c9f1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3143",
   "bill_openstates_id": "ac4a23dd-046c-4aac-bcec-c58b6da650ed",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3160",
   "bill_openstates_id": "1b67c6c9-4d2c-4a9a-b689-a8755775dd0d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3186",
   "bill_openstates_id": "501f73ef-e808-4d24-b9ef-0f3477561291",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3206",
   "bill_openstates_id": "7a064ed6-c05b-4f7d-8392-b446e21abf23",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3268",
   "bill_openstates_id": "0f6d5b56-8b77-4ee8-9bef-303beab5cf61",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3277",
   "bill_openstates_id": "8a569747-f35b-4335-822d-daacbe029cbb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3279",
   "bill_openstates_id": "6803fbb7-1ed9-405a-9c16-56d87e34482f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3280",
   "bill_openstates_id": "aba7a29c-cd24-41ea-89c1-e325df6c731b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3301",
   "bill_openstates_id": "702acc2f-e90d-403e-a121-f1ed0539d11e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3316",
   "bill_openstates_id": "07ac3786-43b1-4996-9b40-a353e5d61a4e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3339",
   "bill_openstates_id": "ebd3e0b3-e5cc-4194-a755-d470aaa46362",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3340",
   "bill_openstates_id": "1a45ecf5-7b54-41df-aab8-237479b4bfa0",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3356",
   "bill_openstates_id": "c48fe343-5aa1-4b8e-ba45-0ac1e22941f1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3367",
   "bill_openstates_id": "ee130a87-6411-4620-b313-700548403721",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3378",
   "bill_openstates_id": "a5bd53c4-d33c-43e7-8d8f-ab56c9ccff96",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3379",
   "bill_openstates_id": "85bd44b6-33b4-47c5-8efb-91fcb2b9efb7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3382",
   "bill_openstates_id": "46f51412-fb95-49dd-b8a6-9792016cc4a3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3401",
   "bill_openstates_id": "61b1b949-c456-423f-9993-a5be901cd11f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3474",
   "bill_openstates_id": "5fa5bce8-ae72-4c1e-98a0-b3bcfd014cf3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3478",
   "bill_openstates_id": "eb67e61d-65a0-4c81-bbb7-718205f34898",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3500",
   "bill_openstates_id": "1be32838-7ff0-4763-a3fe-547eae730546",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3520",
   "bill_openstates_id": "db63cacb-e7ab-4090-9dea-e8488ce3fd15",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3523",
   "bill_openstates_id": "574f31fc-a455-4c84-bfe6-2a116a5149a6",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3525",
   "bill_openstates_id": "f05a39c3-3cbc-4438-ab0e-ee2b628e4c36",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3526",
   "bill_openstates_id": "e0bc7b5d-e90b-4a9c-9931-9dcdcfaaff47",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3532",
   "bill_openstates_id": "2ac45a5c-b258-452b-b81b-b40b08ad4790",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3546",
   "bill_openstates_id": "4c349ba7-dc26-401a-8420-3ebc5a424283",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3547",
   "bill_openstates_id": "c75017b1-128d-4cbc-b97c-376f5e20084f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3548",
   "bill_openstates_id": "527d90b7-4b94-4177-809d-cbf6ad71047d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3554",
   "bill_openstates_id": "e0b96a6b-e4f1-42ff-923d-59038c8182ae",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3555",
   "bill_openstates_id": "7bdd873c-2475-4198-b02d-2e0cadf11708",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3563",
   "bill_openstates_id": "6b55dd86-4c22-4502-a429-00d458453531",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3564",
   "bill_openstates_id": "d7102e35-c711-4f34-9704-76858c3a60bc",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3565",
   "bill_openstates_id": "403fdc53-8315-4541-9480-bff2864213a2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3567",
   "bill_openstates_id": "c2dfec3e-8a08-4001-a469-8961f22de8c8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3568",
   "bill_openstates_id": "569e8aa6-8d4f-4bdc-b266-936637a2a920",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3595",
   "bill_openstates_id": "8245604a-5af9-43dc-bc91-cc4e1767dac6",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3608",
   "bill_openstates_id": "bcedf72b-ddfa-49bc-81a3-9199b9b7f84d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3614",
   "bill_openstates_id": "1ff5f2c2-03f5-4274-929a-9ebc693ddc5f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3625",
   "bill_openstates_id": "aa127920-3fbc-4d83-9517-05a452d6c535",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3634",
   "bill_openstates_id": "a902c244-b0dc-40b9-9198-7a14598df130",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3645",
   "bill_openstates_id": "0e00c289-5ee6-4475-818f-1fc8e8b4eca1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3660",
   "bill_openstates_id": "630323b8-29a7-4b48-8eca-b62c615f35ca",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3661",
   "bill_openstates_id": "f425db36-9860-43fb-9110-50517a2e1a06",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3662",
   "bill_openstates_id": "8f6a1d77-1749-4906-a161-4389ced08534",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3686",
   "bill_openstates_id": "28abdb2c-ce8b-47c9-a6d9-c0227a3867f4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3740",
   "bill_openstates_id": "2141f2f2-a623-4bce-8387-a3ccee817a8a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3756",
   "bill_openstates_id": "d0d5427a-1f91-4e29-93a9-33afc44097e0",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3761",
   "bill_openstates_id": "e4e84bfc-9d96-4494-a18c-ffc9a09cb2f3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3774",
   "bill_openstates_id": "fe274462-6e2a-48e9-876e-36ddb20eb0e1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3775",
   "bill_openstates_id": "5d5de9c1-7407-4e50-89a7-879ff75af969",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3776",
   "bill_openstates_id": "89cf0859-3f4c-45bd-b0d9-1d3139bc9653",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3784",
   "bill_openstates_id": "85436844-3039-4b80-b70b-eed10b0dea77",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3796",
   "bill_openstates_id": "74a24574-32ae-44cd-b76e-4917fc7f604d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3804",
   "bill_openstates_id": "f6e77170-fb85-4f2d-a362-e52bf4f6fc24",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3817",
   "bill_openstates_id": "49aedf21-863b-4990-8968-50be8282a753",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3848",
   "bill_openstates_id": "d6777ad9-7887-4e7f-9343-21b51fead96c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3858",
   "bill_openstates_id": "b2e1adf3-ec09-42bf-9b2b-72bde1392590",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3859",
   "bill_openstates_id": "0cf3490f-4fb9-4e85-908e-e2f4438aef11",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3880",
   "bill_openstates_id": "d8228b84-41ac-4c97-8a0e-2779ccd2a64c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3882",
   "bill_openstates_id": "43c21dd5-6aae-4e36-bed0-4d15905679b8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3885",
   "bill_openstates_id": "36978c9a-331a-4cd1-875a-a55390a0473b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3888",
   "bill_openstates_id": "e2dbe1e4-3f9b-4a4a-ac55-821485f6502a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3894",
   "bill_openstates_id": "94f37e46-bb35-48e4-b648-84e61b9a5013",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3903",
   "bill_openstates_id": "65accc91-b4d6-451c-bf8b-a718110b1603",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3929",
   "bill_openstates_id": "7f8ee0df-142a-4f09-a791-97910a0f5085",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3943",
   "bill_openstates_id": "cd41d627-ea2c-4334-a1e0-0df2caedf2d6",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3946",
   "bill_openstates_id": "6f753846-55db-449a-929e-94ac54b95d3a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3962",
   "bill_openstates_id": "6226a546-3e7f-4f52-97d5-8f9674694d9e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3968",
   "bill_openstates_id": "01d12275-6617-45d2-9088-0d6233a4bc62",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3996",
   "bill_openstates_id": "341d20ec-2bc1-423a-9857-d5398bdbc4b3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4015",
   "bill_openstates_id": "2a09f0f6-5d4e-4b6f-bc9e-e9638fcde6b9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4029",
   "bill_openstates_id": "e3fd4df7-6f1e-4e9d-9ef7-5a021883a935",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4036",
   "bill_openstates_id": "d78cf889-75a3-41df-ae20-7a7903123a91",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4045",
   "bill_openstates_id": "77f43964-8806-45d1-8346-997e38c1fcab",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4046",
   "bill_openstates_id": "dd992807-8919-4585-9b9f-5104846c5a20",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4057",
   "bill_openstates_id": "052d05f4-c8f8-43bd-859a-9275bd3a6e52",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4070",
   "bill_openstates_id": "7bce5f78-a0c6-451a-9e51-f3563512e7ba",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4071",
   "bill_openstates_id": "30f95ffb-e9b4-4e44-84c5-0cecac9d41f8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4083",
   "bill_openstates_id": "bf5982e1-850d-434a-8cef-d90126f5c8cc",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4085",
   "bill_openstates_id": "165d8c51-8315-4036-ae33-feed3d41a906",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4093",
   "bill_openstates_id": "cbc9a4f7-4801-4d00-af79-96578398f6e9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4150",
   "bill_openstates_id": "34b6f571-d981-4b1a-8bd3-9e6ee7467acb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4151",
   "bill_openstates_id": "b5bbc093-0b41-455a-86e3-4d76d1652e6a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4202",
   "bill_openstates_id": "ca549f3a-645d-4369-9a6f-fe27f3e58420",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4204",
   "bill_openstates_id": "46dbd547-e774-4e89-88fb-413233b150e4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4218",
   "bill_openstates_id": "c05720cd-2ccf-48af-8d96-89f331f9f557",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4249",
   "bill_openstates_id": "39ba0ca0-a587-4a94-85d8-e28129ecc204",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4252",
   "bill_openstates_id": "ca8455c3-5b65-4bb6-b81a-5652c9cfee1b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4254",
   "bill_openstates_id": "fe6f1ccb-fbb3-4866-a848-b91f0ede4c58",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4255",
   "bill_openstates_id": "b05c487a-8946-4439-a5a9-53924a800de2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4285",
   "bill_openstates_id": "c5551340-b228-400f-94df-30936954ad70",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4330",
   "bill_openstates_id": "72fd2141-93d1-4b63-bd4d-a203b465b69b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 8",
   "bill_openstates_id": "29c07571-f608-4f13-812e-7ca763dc0fa9",
   "live_url_fallback": ""
  }
 ]
}
```
**Run B (30):**
```json
{
 "jurisdiction_iso2": "MA",
 "session_code": "194th",
 "artifact_types": [
  "bill_summary"
 ],
 "include_org_research": false,
 "include_concept_statements": true,
 "include_policy_statement": false,
 "limit": null,
 "retry_failed": false,
 "full_sweep": false,
 "regenerate_changelog": false,
 "dry_run": true,
 "background": true,
 "bill_candidates": [
  {
   "gov_id": "H 2024",
   "bill_openstates_id": "e21c338f-ce9a-4bcd-b744-21c613933258",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 2025",
   "bill_openstates_id": "ef948988-f1b0-4c2d-816a-a7ae6cd5b5eb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5510",
   "bill_openstates_id": "f7b3b92c-27e8-46ea-980c-ad72eddc7d96",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5518",
   "bill_openstates_id": "f572506a-f1c8-41c1-8b6b-8c84d69e6b70",
   "live_url_fallback": ""
  },
  {
   "gov_id": "H 5630",
   "bill_openstates_id": "33ff696a-a53f-4a8d-8324-9da9623017c9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 4532",
   "bill_openstates_id": "34ddff2d-cc6e-4b64-bead-5050867d81f2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 4634",
   "bill_openstates_id": "953def12-433e-4b87-8aaf-e950a897685e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5095",
   "bill_openstates_id": "726ab87f-74de-4591-a33c-34796c843c8e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5453",
   "bill_openstates_id": "50e31142-60a8-47f7-b566-20ba91d88b8c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 5791",
   "bill_openstates_id": "db0acb0f-13f5-4f6c-a178-3a6b53c3087d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HD 6185",
   "bill_openstates_id": "7a12bf6d-1ba2-46e8-bf4a-010d14c0f213",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2525",
   "bill_openstates_id": "6344d956-c33e-40d9-80f5-3a892a4a3b7f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 2670",
   "bill_openstates_id": "41f0c6b1-c1cc-463f-9556-3adedb6ae79a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3054",
   "bill_openstates_id": "615b4c2b-c4d1-4fe6-9477-33515ea23211",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3100",
   "bill_openstates_id": "e29e0aa2-86ef-40cf-b049-489d2d7e8448",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3111",
   "bill_openstates_id": "65e129cc-23f6-420d-8800-268c2501f8f1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3121",
   "bill_openstates_id": "9bb6363a-e1d6-4e8d-a6fb-aa8f71cea1d8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3143",
   "bill_openstates_id": "ca909316-10fb-4f8e-a1f5-7e3725f13c0d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3166",
   "bill_openstates_id": "fd040a2e-387a-4806-a61a-8ab132ed4e75",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3178",
   "bill_openstates_id": "641cd923-73e9-42ff-a4a5-a10f85359ad2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3228",
   "bill_openstates_id": "1e64358c-4148-494e-b8c3-3667eb5d0c62",
   "live_url_fallback": ""
  },
  {
   "gov_id": "S 3290",
   "bill_openstates_id": "863b79b4-6d15-451c-ac44-f8f76f0d0806",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2629",
   "bill_openstates_id": "77b8340d-7db4-4238-ba07-1b2ac407b2d8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2715",
   "bill_openstates_id": "740f3a0e-5702-454e-a4b2-1d6f22777b78",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 2809",
   "bill_openstates_id": "7bd4600a-f168-4795-9bc0-799ad105e6f3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3171",
   "bill_openstates_id": "ffcd21df-f390-46fb-a81b-5706a1f15c0e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3420",
   "bill_openstates_id": "081ad3de-439b-41f1-a72f-911b41836df5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3633",
   "bill_openstates_id": "cf361999-cbd3-4bc1-9db1-94cdd058f410",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 3941",
   "bill_openstates_id": "f95a775f-1eec-43c2-8e1d-0b4c59bb2fea",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SD 4030",
   "bill_openstates_id": "064297d6-617f-47fe-b8ff-582b27b8d6c4",
   "live_url_fallback": ""
  }
 ]
}
```
## Order and who types it
Prod types each call on the Mac's ddp-sync (resume LegBot first: a pause holds the start of runs): dry run of the step, expect `candidate_mode` = `explicit_list` and the bill count of that step (10, 850, 30) with 0 ensure failures; then the real call; poll `GET /trigger/bill-artifact-generation/<run_id>` until it ends; post the counts and the run id; **after step 0, wait for the PM's word before Run A; after A, start B only if the gates and the clock allow (below).**
## What it writes, and the estimate (from the Washington run's measured pace and the sizes above)
**Writes (summary only):** 890 `bill_summary` updates in place, live on write (`BILL_ARTIFACT_REQUIRE_REVIEW` false); with all 8 types about 7,100 writes. **Time, an ESTIMATE:** the Washington run's measured pace was **about 2.9 bills a minute while running** (203 bills in 107 minutes including a 37-minute pause; mean generation time 31 s per bill, 2 bills at once on one model worker, about 1.5 effective). Using that and these sizes (assumed per-bill times: tiny 20 s, 1 to 5k 30 s, 5 to 25k 60 s, 25 to 100k 150 s, above 100k 400 s: the last two are guesses from one Texas bill), **all 8 types: about 5.6 hours for the 850 and 2.3 hours for the 30 above 100,000 (7.9 hours in all); summary only: about 1.7 hours and 0.7 hours (about 2.4 hours in all).** The big-bill figure is the weakest (a range of 0.5 to 2 hours for the 30). **Cost:** no metered cost; the broker write load is the pattern of the Washington run, lighter with summary only.
## Gates and timing (the newsletter send is Jan 1 14:00 to 16:00 UTC)
Start only when: the Washington run has ended and LegBot is resumed and idle; **no release, restart or nginx step in flight or due**; no scrape, load or archive running or due (tonight's nightlies start about 02:00 UTC and their LegBot follow-ons queue on the same single model worker: a long run here delays them, that is a trade-off for Ramon); CAMS clear; the start minute **outside :08 to :15 and :38 to :45** past the hour (and the :17/:47 import ticks); the website healthy at the start; Ramon's words at prod quoted. **Latest safe start: for summary only, any time before about 08:00 UTC on Jan 1 (it ends well before the send); for all 8 types, about 04:00 UTC, and I would still want the run to be paused by 10:00 UTC on Jan 1 whatever it has finished, so the site is quiet for the send (bills done keep their summaries; the rest stay as they are).** If started right after Washington (about 22:40 UTC): summary only ends about 01:15 UTC; all 8 types about 06:40 UTC.
## Stop lines (prod watches; the send is the next big load)
Pause (the PM runs `ddp-sync pause` on prod's request; it holds every bill still waiting for a slot, so at most the 2 running bills finish; resume only on Ramon's words) if: **home page p95 above 1.0 s for 2 minutes; broker 5xx above baseline for 3 minutes; no progress for 30 minutes** (the same as Washington). **The required-class refusal line (above 3% in 5 minutes): Ramon removed it for Washington; I recommend the same here, but it is his to say: please ask him, and say so in the approval.**
## Checks after (counts only; I read the Mac side)
Per step: the result payload (bills considered, ensure-failed 0, generated/failed); on the broker: **how many of the 890 now have a `bill_summary` row that is complete (and not yet reviewed), and how many `failed`**; the website's refusals and home p95 for the hour after. **A bill declined again:** recorded as a failed row, not retried; **no automatic rerun**; a later `retry_failed` run on the same list is a separate request after Ramon sees the counts. The 3 dropped bills and the 1,552 declines and 3,441 with no archived text are out of scope.
## Not authorized by this note
Any run before the Washington run ends and before Ramon's words at prod; the whole session; `full_sweep`; `retry_failed`; org research; any other state or list; overwriting approved artifact types (unless Ramon chooses the 8-type option after prod's read (1) above).
