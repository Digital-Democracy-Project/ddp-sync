# REQUEST (NOT A GO; dev agent, State Specific Handling, 2026-12-31 ~20:05 UTC) for the prod agent: the exact request bodies for the Washington 268-bill LegBot run (the 2025-2026 bills that have archived text and no summary at all). Ramon wants this run NOW; YOU call it, on his words at prod.
**Ramon's words (relayed by the PM from the PM session, ~19:25 UTC, answering the Washington gap): "MLX is idle, so let's launch it now". This note gives you the bodies as written; it is not a go: the call needs Ramon's own words at prod (the PM writes the relay).** Same route and shape as the Texas 13-bill run you started at 02:12 UTC (`legbot-session-c9c84bbf6433`, SYNC-314): the Mac ddp-sync's explicit-list mode (`POST /trigger/bill-artifact-generation`, SYNC-63), **one run, the explicit list of 268, never the whole session**, the same artifact types and flags (`include_org_research` false: no metered cost). Send it to the Mac's ddp-sync at the base address production ddp-sync already uses for it, with the key it already uses (neither is written here). **Do not send the "automated trigger" header** (manual run, not the archive hook).
## What the 268 are (read on the Mac replica, SELECT only, counts only)
Washington `2025-2026` bills for which the broker has **no `bill_summary` row at all** (never dispatched; list pulled by the PM from the broker, select-only). **All 268 exist on the Mac replica with the matching bill number; every one has archived text of more than 140 characters and no error document (268 of 268, 0 error documents, 0 without text).** Sizes (longest stored version of each bill): smallest 293 characters, **median 2,796, 90th percentile 4,821, largest 51,424** (no bill above 100,000; the whole list is about 931,000 characters). Kinds: HR 107, SR 88, HJM 16, HJR 14, SJM 13, SCR 11, SJR 11, HCR 8 (resolutions and memorials; no ordinary bills). Washington is on the Mac's LegBot allow-list (`wa`) and `legbot_replica` is true.
## Order
(1) **Gates** (below); **resume LegBot first** (a pause holds the start of runs). (2) **Dry run** (body below with `dry_run` true): expect `candidate_mode` = `explicit_list` and **268 bills considered**; read the planned dispatches; **stop and report if it says anything else.** (3) **Real run**: the same body with `dry_run` false; it answers 202 with a `run_id`; poll `GET /trigger/bill-artifact-generation/<run_id>` until it ends; **watch the stop lines (below) the whole time.** (4) Post the result counts (generated, skipped, failed, per artifact type) and the run id here.
## The body (set `dry_run` true for step 2, false for step 3; nothing else changes)
```json
{
 "jurisdiction_iso2": "WA",
 "session_code": "2025-2026",
 "artifact_types": [
  "bill_summary",
  "bill_pros_cons",
  "bill_vote_yes_frame",
  "bill_vote_no_frame",
  "bill_supporting_orgs",
  "bill_opposing_orgs",
  "bill_impact_analysis",
  "bill_topics",
  "bill_changelog"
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
   "gov_id": "HCR 4400",
   "bill_openstates_id": "533bcd36-51ef-4847-8264-93959f5bc5d9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HCR 4401",
   "bill_openstates_id": "40af73f2-8404-46be-96d1-1bb1186cb8aa",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HCR 4402",
   "bill_openstates_id": "89bf5cfe-0c9c-467e-9a54-073496ec5337",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HCR 4404",
   "bill_openstates_id": "0a9797d8-74ea-4e72-9e6e-830c9b309a75",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HCR 4405",
   "bill_openstates_id": "53c776e7-e15e-4f1b-a094-95b4ec1100d7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HCR 4406",
   "bill_openstates_id": "fab82bb5-df92-4f19-adbd-dda836d328ab",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HCR 4407",
   "bill_openstates_id": "a2b6229e-4dbd-4e18-b949-38d77e058cd1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HCR 4409",
   "bill_openstates_id": "0e4de6d9-cda7-4b71-a3f5-b0ade9c51d21",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJM 4002",
   "bill_openstates_id": "35edee51-24d1-4194-93c4-934a0c7f4322",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJM 4003",
   "bill_openstates_id": "b2ed5d3e-1115-4232-80dc-875e2344979e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJM 4004",
   "bill_openstates_id": "4015e426-3b10-46d3-9139-67149980dd89",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJM 4005",
   "bill_openstates_id": "da7038f8-a79c-4d08-b64a-27c7d42665eb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJM 4006",
   "bill_openstates_id": "0af69bbf-05e8-4dc7-81e4-055adcab509f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJM 4007",
   "bill_openstates_id": "d2ad0782-e974-4386-b5a2-994071e4e2f4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJM 4008",
   "bill_openstates_id": "6ca884be-f474-4075-9eb4-064cc21ad3e5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJM 4009",
   "bill_openstates_id": "8402fdb5-15c6-428c-88ae-b3aca166f30f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJM 4010",
   "bill_openstates_id": "3f566752-34f9-4c4a-974b-f633b815decb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJM 4011",
   "bill_openstates_id": "9dbbc227-4ed7-4e37-bb67-2c3ad493baef",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJM 4012",
   "bill_openstates_id": "580fe841-c031-4ac4-a93b-01f6e0c691c3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJM 4013",
   "bill_openstates_id": "54e1e333-94d6-4436-b0d4-07cd6bbefdcf",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJM 4014",
   "bill_openstates_id": "77804e41-819c-451b-a1d5-81049e2a5c5c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJM 4015",
   "bill_openstates_id": "89ac9677-2373-492a-bf7e-23e166b7805d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJM 4016",
   "bill_openstates_id": "faf49665-480b-4636-a927-0be500e82a6c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJM 4017",
   "bill_openstates_id": "5c1b43e2-8e2b-4173-90fb-0bcaa1bfcfc5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJR 4200",
   "bill_openstates_id": "5b771cf5-6b83-4258-bb25-25523d0dac73",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJR 4201",
   "bill_openstates_id": "b39678fe-b00f-4188-bd8c-83b5473ed186",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJR 4202",
   "bill_openstates_id": "5b75186d-5477-40a8-9911-c012fc885b25",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJR 4203",
   "bill_openstates_id": "381b6afe-3515-4e80-a74a-41860c62e6ea",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJR 4204",
   "bill_openstates_id": "ba042736-4864-4de9-932a-008cc4ad665a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJR 4205",
   "bill_openstates_id": "81bbf47e-5343-4964-9e97-de9ee3b15a9b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJR 4206",
   "bill_openstates_id": "147edf78-dbd9-460b-8a80-6c900f6b69b3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJR 4207",
   "bill_openstates_id": "14b28910-1b8a-439f-8492-5d9c0884c349",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJR 4208",
   "bill_openstates_id": "a0de6d96-fa7b-46ef-bc8b-2e5abc8d8a61",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJR 4209",
   "bill_openstates_id": "0a6df22f-0f67-45ba-92fa-7a433593259a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJR 4210",
   "bill_openstates_id": "c8b0f33d-e108-4d4b-8b25-b797fb9f35eb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJR 4211",
   "bill_openstates_id": "4e8b22d1-74be-42e1-9fb5-0851fd265ff1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJR 4212",
   "bill_openstates_id": "0bff8fb7-b643-460b-a629-45647e2827db",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HJR 4213",
   "bill_openstates_id": "2a4b869d-dc87-4e03-8b7f-e5ef3d4768af",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4600",
   "bill_openstates_id": "a31f4fb1-0356-45e7-8334-040459893b0f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4601",
   "bill_openstates_id": "80fd85bb-e140-4e9b-a619-3dc32d742fe4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4602",
   "bill_openstates_id": "6963763a-f2e3-4776-a8d0-0ffc76a82e40",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4603",
   "bill_openstates_id": "7434e8bc-560c-4e74-8ff0-bf6fba101153",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4604",
   "bill_openstates_id": "2ea0e620-443f-4f30-8783-2102e875301d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4605",
   "bill_openstates_id": "cb0ec333-635a-43a0-9a49-d45649bdbb5f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4608",
   "bill_openstates_id": "473d287e-caee-4703-aa8c-c05b396edd76",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4609",
   "bill_openstates_id": "4fc8a74a-9b2a-4922-abd6-64d2ece4d614",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4610",
   "bill_openstates_id": "dfbaa4a0-0a22-46f5-bcfc-ee6b5546ec4c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4611",
   "bill_openstates_id": "bff1f011-ffa5-4165-981b-2a1c407f2b3b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4612",
   "bill_openstates_id": "2c80c866-de18-4a3c-bbfe-50eed1f32a9e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4614",
   "bill_openstates_id": "c3fde02d-2eca-495d-a9ed-c517c398609c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4615",
   "bill_openstates_id": "c27c3d9e-0301-4700-aed5-f3d1bc7603d8",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4616",
   "bill_openstates_id": "66a60f9a-c3a4-464b-9911-284b45e0d00a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4617",
   "bill_openstates_id": "88de946d-7d4c-4c9e-ada7-dd2083fe2daf",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4618",
   "bill_openstates_id": "e48699b5-6b15-4822-b671-345eae25ce84",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4619",
   "bill_openstates_id": "e75e3945-aa92-4268-8895-b1512ac6bd51",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4620",
   "bill_openstates_id": "525bd226-f786-4300-8a72-80178aac40b2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4621",
   "bill_openstates_id": "92296c91-9753-4549-bfa6-0d3964996c94",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4622",
   "bill_openstates_id": "0268bdc2-9dd4-46e5-a578-c48381f58cd6",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4623",
   "bill_openstates_id": "d671de5d-673e-47f5-b1a0-304e88906b78",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4624",
   "bill_openstates_id": "18147472-977f-418c-8f5b-e3e775a67e5a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4625",
   "bill_openstates_id": "c33e0637-f031-4a5b-b75d-784035e98978",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4626",
   "bill_openstates_id": "4ffd97b1-87d1-4d63-86ba-bd95dab90fde",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4627",
   "bill_openstates_id": "2b4d2f2b-06cc-47bd-b2e6-03b5af921d06",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4628",
   "bill_openstates_id": "84279125-87da-4597-a4da-352a21ccce6e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4629",
   "bill_openstates_id": "c25e8915-34db-4eba-8f77-c9a5d60cd4a3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4630",
   "bill_openstates_id": "a3e6e89f-be8e-4a93-85d7-c2a34eee60b4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4632",
   "bill_openstates_id": "e378df2b-6bc5-454e-b7d7-a8b8cd0e044d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4633",
   "bill_openstates_id": "21dc06a0-ee68-4452-9a4f-97bfb3507665",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4634",
   "bill_openstates_id": "aeb04c8c-4748-442f-821d-7f8a74287fab",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4635",
   "bill_openstates_id": "475fcf14-ab88-47c3-9d0b-8fd950c47341",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4636",
   "bill_openstates_id": "24035dbc-9ac2-4fce-9f99-d75bcb6c15bd",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4637",
   "bill_openstates_id": "81a95874-82d6-42f5-a946-f23022e157f9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4638",
   "bill_openstates_id": "a0fdafd1-e6d3-48e8-aa79-b9ef1e9a1200",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4639",
   "bill_openstates_id": "f96c916f-5d42-4a49-9ec8-3b4d3f329de1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4640",
   "bill_openstates_id": "4295548c-a2a7-4a9c-8ab7-87314cd8f91c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4641",
   "bill_openstates_id": "33039c35-ef8e-4aa1-a0d1-f7ab1addb019",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4642",
   "bill_openstates_id": "023553c1-d109-4a59-b70d-e3f3ef9795da",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4643",
   "bill_openstates_id": "920ac0a3-e59c-4512-a6aa-671d60e07ebc",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4644",
   "bill_openstates_id": "df26d0b4-2e0f-48b8-8af6-a44af9d5fe18",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4645",
   "bill_openstates_id": "8995bdac-4589-4b1a-b745-f1ff78fa59a1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4646",
   "bill_openstates_id": "0708f5a5-9832-42f9-b30d-0ac0b85bccbd",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4647",
   "bill_openstates_id": "d6c6f1c2-17a6-4703-a317-fa98e23e484b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4648",
   "bill_openstates_id": "20273c3b-e0fe-4777-b265-85f234b5a080",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4650",
   "bill_openstates_id": "a403c435-7117-4097-ab0f-2d9037d912b4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4651",
   "bill_openstates_id": "d9ac33b7-19d7-43f6-90d2-f2680f73583c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4652",
   "bill_openstates_id": "239c75fd-50d0-44a7-8f33-30bcb266ff8d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4653",
   "bill_openstates_id": "f548b329-5348-4b43-8d5d-488b5d3325c5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4654",
   "bill_openstates_id": "ba9ec834-ca3a-424c-b571-063eb8164cc6",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4655",
   "bill_openstates_id": "6b7e7a03-320f-4b8d-9205-81e51e911fdb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4656",
   "bill_openstates_id": "24a45844-5dce-4158-9377-b128c0cd1547",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4657",
   "bill_openstates_id": "b974b195-61ef-428c-bef2-166245b68d77",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4658",
   "bill_openstates_id": "67265272-5ea8-4e08-aff6-88c1f2e5d48c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4659",
   "bill_openstates_id": "65ea823f-7645-415f-b577-1202321da870",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4660",
   "bill_openstates_id": "3f9b6657-5f7a-4287-a86f-238b244b11ed",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4661",
   "bill_openstates_id": "20e315c3-142a-4373-9bf0-01f4e191d58b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4662",
   "bill_openstates_id": "d898138b-a6e2-4901-b396-30df1409460a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4663",
   "bill_openstates_id": "c9c4a884-10e5-4620-82c1-6ad913c40119",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4664",
   "bill_openstates_id": "f37d5b75-2463-4d9a-a103-f8a87af755e0",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4665",
   "bill_openstates_id": "8a911408-1ed1-46ab-8fe4-5dbc38f8d92e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4666",
   "bill_openstates_id": "c60b8c88-41c1-4a80-b4cd-4b69a91fe69b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4667",
   "bill_openstates_id": "182653af-662c-4552-83b5-3e839d9e9a5a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4668",
   "bill_openstates_id": "70e11605-c088-4d2e-b124-67b8667bb363",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4669",
   "bill_openstates_id": "0cd1dba7-8bf0-439f-9b0f-8f0b91f51336",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4670",
   "bill_openstates_id": "980eadfe-8052-4959-b93b-d7f8fe3b4f35",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4671",
   "bill_openstates_id": "205f9e5c-e890-4e30-9b33-482d2fa28020",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4672",
   "bill_openstates_id": "edf5dcd5-07e9-4ed3-9744-4623b9e41187",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4673",
   "bill_openstates_id": "a167fff3-0724-4a00-bc18-24c0140da508",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4674",
   "bill_openstates_id": "96856a40-2030-49d2-b3b2-1ba11243ef2c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4675",
   "bill_openstates_id": "9eea4d60-b8a6-464d-b4be-acfc5364290a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4676",
   "bill_openstates_id": "901407ef-71b8-42b9-aba8-51709c8b4170",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4677",
   "bill_openstates_id": "791152e5-32fb-4401-88ce-d5eb1f091957",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4678",
   "bill_openstates_id": "853019c9-2582-4399-b0c5-87f874cba034",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4679",
   "bill_openstates_id": "d016497d-2ca4-4e82-8689-0399ce593b13",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4680",
   "bill_openstates_id": "c33a3041-d2e2-4153-887c-dcaba47b6842",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4681",
   "bill_openstates_id": "74141cd4-4cd6-4bc3-89e7-94208cf2d144",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4682",
   "bill_openstates_id": "5a37ef25-9cda-45c2-a082-d49654a8ee32",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4683",
   "bill_openstates_id": "149bf50b-eef7-4123-bf9e-07c18d502ed1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4684",
   "bill_openstates_id": "387b0789-467d-4b4c-9bc8-6677cd4767c1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4685",
   "bill_openstates_id": "a90f2765-e311-4109-9d36-e857a3f8fe1b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4686",
   "bill_openstates_id": "ddfcdb5a-99bb-4fed-aa2d-fa6de98876b6",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4688",
   "bill_openstates_id": "a7b71da0-1349-4d43-9f68-90eef5bc7e31",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4690",
   "bill_openstates_id": "7206689c-0712-4bb4-8bd0-9c525585dce5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4691",
   "bill_openstates_id": "bad378ea-ae0f-45f8-91d1-1b13b08aff71",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4692",
   "bill_openstates_id": "2cd68f9e-a02d-4a71-bb5c-9b7306145e8e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4693",
   "bill_openstates_id": "10dd5bc6-a7f8-45c4-a952-ae3abf2d2443",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4694",
   "bill_openstates_id": "c69871e6-9483-4ad3-af54-ad691895da14",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4695",
   "bill_openstates_id": "9c783373-4cd8-4c41-aaa7-69a02eedcd4d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4696",
   "bill_openstates_id": "1af7089f-be6d-4fdd-b81a-bd35c936e536",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4697",
   "bill_openstates_id": "5ceb134f-5f56-4a53-8f2f-96644a44b3d9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4698",
   "bill_openstates_id": "33048deb-45d7-4da1-99e6-0fe2eaea6176",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4699",
   "bill_openstates_id": "34effcd1-5935-4f60-bf4d-f53541f0bfd7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4700",
   "bill_openstates_id": "74fc4e32-7c87-4b51-b476-50b85c55ebf7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4701",
   "bill_openstates_id": "ca288e51-d122-4eeb-b493-9b762731fb81",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4702",
   "bill_openstates_id": "afc88d79-8b0a-47bf-aa43-51e67cdb345c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4705",
   "bill_openstates_id": "686a7a9f-8e6c-446e-a76f-a68d6bfad98c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4706",
   "bill_openstates_id": "6e28d70b-a4e2-4732-81e8-bf96a61238bb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4707",
   "bill_openstates_id": "5bdf494b-847c-46eb-8597-38e94c28cf6a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4708",
   "bill_openstates_id": "0310fa00-bf52-428e-85b0-337ab1aa2af0",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4709",
   "bill_openstates_id": "8e481c75-2389-405a-a425-8c5b5c391687",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4710",
   "bill_openstates_id": "50f0f6f1-a004-43bd-87ac-9477c204f001",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4711",
   "bill_openstates_id": "79d6125f-780b-4f8e-9e24-64b0bf660698",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4712",
   "bill_openstates_id": "5a9a45ae-a795-4a7d-b7dc-3bd86a9fbf23",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4713",
   "bill_openstates_id": "e16dfbd0-4d25-445f-a55b-3e8484ed930a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4714",
   "bill_openstates_id": "64320401-31f3-4706-bf14-52b3e47b5159",
   "live_url_fallback": ""
  },
  {
   "gov_id": "HR 4715",
   "bill_openstates_id": "01339587-158d-4008-a253-a90d850fb25e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SCR 8400",
   "bill_openstates_id": "0482501f-4da1-48fb-93f0-6c25cb006df0",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SCR 8401",
   "bill_openstates_id": "16e3812b-1202-453e-86f0-e7c44c21474e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SCR 8402",
   "bill_openstates_id": "238c934a-479d-4aa5-9fbd-7a50f10ad110",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SCR 8403",
   "bill_openstates_id": "bab0dfab-b1b1-4975-b6a7-99d401806994",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SCR 8404",
   "bill_openstates_id": "1df7dbfe-d947-4fd8-8eb4-faa9c2558239",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SCR 8405",
   "bill_openstates_id": "529b7ec5-a187-4d5b-9a65-bb71e6e9b941",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SCR 8406",
   "bill_openstates_id": "9a9ac927-8b3a-441c-82f1-62c1a4cf8951",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SCR 8407",
   "bill_openstates_id": "13ef6020-67f3-4541-940d-a29bd11a9132",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SCR 8408",
   "bill_openstates_id": "f9dce135-74cf-4b7f-a3a8-e3483dddb276",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SCR 8409",
   "bill_openstates_id": "1cf499c4-c939-45d0-ac32-36680af4135d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SCR 8410",
   "bill_openstates_id": "c5093cbf-48b9-4f85-8aaa-b46db10a815d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJM 8001",
   "bill_openstates_id": "0a26918a-3cf7-4163-b2e1-430adca875c6",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJM 8002",
   "bill_openstates_id": "ff74c41f-c2ad-4720-bd6d-a6f14c10552d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJM 8004",
   "bill_openstates_id": "70ba872d-34f8-4c16-bae0-c18a458d00d6",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJM 8005",
   "bill_openstates_id": "c7dc8ae0-d75d-47a8-978c-76213f8f56c3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJM 8006",
   "bill_openstates_id": "77e8592e-0bbd-4846-9103-36151b8be33a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJM 8007",
   "bill_openstates_id": "081f79a5-35c9-41b8-b3f5-6b389c8e56eb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJM 8008",
   "bill_openstates_id": "6e122589-f4b4-4327-9af0-1644d990bac5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJM 8009",
   "bill_openstates_id": "c5bef96f-ad7d-44b5-8d46-4cf3d7d783b4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJM 8010",
   "bill_openstates_id": "5435d32b-a8fb-4c4a-af00-d35ce8549297",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJM 8011",
   "bill_openstates_id": "c14158e5-24bd-449c-b98d-75d2ee5d702c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJM 8012",
   "bill_openstates_id": "6bc23c1e-7818-4e85-85eb-e0d26984c3dc",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJM 8013",
   "bill_openstates_id": "227404a1-2c57-4ce0-ac5b-236b932c1aaa",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJM 8015",
   "bill_openstates_id": "6783de0a-e651-4a53-807c-00c28a42bc03",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJR 8201",
   "bill_openstates_id": "2e55d912-2679-4f39-895a-45a129c72b7e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJR 8202",
   "bill_openstates_id": "5be24c12-8c4f-4d8a-a35b-9ad30b662cd1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJR 8203",
   "bill_openstates_id": "7db39d02-0358-468b-8587-2d7917af2a06",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJR 8204",
   "bill_openstates_id": "9bc91631-a770-4825-972b-7322ed6cea27",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJR 8205",
   "bill_openstates_id": "684822e4-5e07-4ff9-ab43-e4175bf34b31",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJR 8207",
   "bill_openstates_id": "b8bacbb9-3180-4d0d-9713-c94f42d3f509",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJR 8208",
   "bill_openstates_id": "9bb15418-cb14-4184-9cc5-855e865504b0",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJR 8209",
   "bill_openstates_id": "b02a22ed-4e41-44f2-8d90-e9e6467971c0",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJR 8210",
   "bill_openstates_id": "d5092e35-8fe0-4fab-bd01-5bfa7a003787",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJR 8211",
   "bill_openstates_id": "e98cdd9c-a5ea-413d-9f5b-cd27d41a1622",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SJR 8212",
   "bill_openstates_id": "9d16f21a-4ff0-4b79-bfc4-041a4325d3b9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8601",
   "bill_openstates_id": "f66f0736-35ee-4fbe-ab0e-589d4814df92",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8604",
   "bill_openstates_id": "f122cd36-e26c-49fd-8a66-2ffba22b46a2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8605",
   "bill_openstates_id": "a935db52-677e-49bd-be06-c8188e63a275",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8606",
   "bill_openstates_id": "e6fb8139-4cb8-4c84-aa6c-64cbd53efced",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8607",
   "bill_openstates_id": "c750f855-ecf3-43ea-a763-32dfd7cc218c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8608",
   "bill_openstates_id": "f2a10de1-204f-48e5-82a2-fa5d6cd23777",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8609",
   "bill_openstates_id": "b2722458-41a0-4548-818e-2c584a77446d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8610",
   "bill_openstates_id": "302d652a-0741-4c88-98b6-72cf7aaa1543",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8611",
   "bill_openstates_id": "d837d505-effc-4b30-80d3-f8f475b63283",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8613",
   "bill_openstates_id": "2050839a-8985-4579-a085-775ed060630d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8614",
   "bill_openstates_id": "ff0e8d85-3418-4a8f-9c05-927d1e3f2471",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8615",
   "bill_openstates_id": "e202ce37-da4c-4e27-b4aa-99cf8fd50612",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8616",
   "bill_openstates_id": "9154fdf6-03a9-45be-a746-f217595efcb9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8617",
   "bill_openstates_id": "0618112c-c229-4a2d-94d0-3fd022b356f7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8618",
   "bill_openstates_id": "02e9c838-99bd-4d1b-9b1a-cd8c739ce7f5",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8619",
   "bill_openstates_id": "5f467055-8a2e-4630-ad30-d253364f3e66",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8620",
   "bill_openstates_id": "747765bc-29d3-4e15-b5eb-b1330081d5bb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8621",
   "bill_openstates_id": "ddb2866f-c57d-431c-95c1-dd4d1b9da966",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8622",
   "bill_openstates_id": "039dac8a-16b1-4daa-b889-28ccb09d4dbb",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8623",
   "bill_openstates_id": "25887232-0590-4baf-9f56-6edc0daa0c2c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8624",
   "bill_openstates_id": "d3c22f07-c886-47eb-9a63-5a50c4cb48f7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8625",
   "bill_openstates_id": "f556304c-08a7-451c-bd98-92391c7f3fb9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8627",
   "bill_openstates_id": "b09b1272-33a2-48a9-87f9-2c3d4a999cc2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8628",
   "bill_openstates_id": "40111e8e-8485-46c2-81d6-48c6fda14f5f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8629",
   "bill_openstates_id": "7247c338-ebb1-4def-83cc-a2c5046c0b7d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8631",
   "bill_openstates_id": "d59d5033-afb4-43aa-9dc0-5c07b5ca767a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8632",
   "bill_openstates_id": "6e86847a-9eba-4e3b-a933-a350efe47be3",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8633",
   "bill_openstates_id": "9f630a54-02f1-4081-a575-32dd0b38c560",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8634",
   "bill_openstates_id": "c57ca42f-f228-430a-a0f2-7bc07ae0afa7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8635",
   "bill_openstates_id": "aa6cc4af-eddd-4577-94f3-075fdd4c6bfa",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8636",
   "bill_openstates_id": "7addad76-ea64-4311-96f1-b6d2badd4912",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8637",
   "bill_openstates_id": "950a5174-b62b-4442-8f13-e39e7d895f7d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8639",
   "bill_openstates_id": "55608a1e-ae64-4b91-ba55-6364f69a4ab6",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8640",
   "bill_openstates_id": "c022e636-b7c5-45cb-92d4-383c816c89de",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8641",
   "bill_openstates_id": "955d33cb-eb0c-4abf-aeb3-adc96c041128",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8642",
   "bill_openstates_id": "7a1763f0-c369-4a62-8710-d3176b807633",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8643",
   "bill_openstates_id": "b5b11f4d-b715-4849-a40f-6b4fbabb2ebc",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8644",
   "bill_openstates_id": "a8150cf7-0c62-49ab-8c40-3c731d365c8b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8645",
   "bill_openstates_id": "e0a04c3c-7aff-4190-bcfc-80d486c8bbf7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8646",
   "bill_openstates_id": "f1f85880-d7c0-4c80-9b7f-3e10880e35dd",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8648",
   "bill_openstates_id": "1ba14b1e-342f-4b80-9413-b05819e8fb08",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8649",
   "bill_openstates_id": "ee679b71-9082-472d-8974-584ca3d4bf43",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8650",
   "bill_openstates_id": "856ce9dc-3830-460b-a93e-32cbd2587510",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8651",
   "bill_openstates_id": "c53279fb-ca0c-4ef0-a133-d126af1db80a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8652",
   "bill_openstates_id": "815aad6a-cfa8-496c-9f6b-3897d11b50ff",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8653",
   "bill_openstates_id": "2dc418fa-ed80-48ae-8635-7a51b0c5567f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8654",
   "bill_openstates_id": "634b6cdd-e6db-4c1d-9787-b5312771ab2c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8655",
   "bill_openstates_id": "f59945d1-86b5-40a6-9abe-c4f141235b31",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8657",
   "bill_openstates_id": "72d89c50-50bd-4823-b1da-31a4a04c529c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8659",
   "bill_openstates_id": "f973503b-1f9f-4e62-9c52-cf0d19defd40",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8661",
   "bill_openstates_id": "8f70a03d-fa1c-41d8-b98f-bbd54ba97afe",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8662",
   "bill_openstates_id": "f26a7580-8be4-4946-9536-b4e782a037d0",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8664",
   "bill_openstates_id": "e0e264d9-e8f8-4dd5-b954-a696c23e1d2f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8665",
   "bill_openstates_id": "66b00740-ad30-4675-992c-72354b5c76c1",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8666",
   "bill_openstates_id": "d2cc8f76-68de-472a-9e48-76de406fb7a2",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8667",
   "bill_openstates_id": "0510e02c-67fc-494a-9186-25aae98f3c5a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8668",
   "bill_openstates_id": "a9c7f61c-842d-4cdd-91cd-c1354cb55729",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8669",
   "bill_openstates_id": "d4308491-2848-4076-a678-400b28251ac6",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8670",
   "bill_openstates_id": "0371c35e-2f22-41bd-ba14-4701834f8c1a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8672",
   "bill_openstates_id": "76f8ec4b-bccb-4b91-95df-434c46c8d1e7",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8673",
   "bill_openstates_id": "648c1539-f465-474f-8fec-6cea1821ef7b",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8674",
   "bill_openstates_id": "755c7717-9070-4ca9-a564-5f10ce15592f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8675",
   "bill_openstates_id": "1413e543-6d10-413c-8f0a-ec6ab5edb35c",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8676",
   "bill_openstates_id": "8d69c2e3-1649-443c-8f1f-90a57c8429ee",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8677",
   "bill_openstates_id": "c5d73a29-31b4-40e4-b78d-05a963ac367d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8678",
   "bill_openstates_id": "ee505932-d94a-42c9-bdbf-9a42e0c96cce",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8679",
   "bill_openstates_id": "f3cdadf7-6882-407c-a303-daaed7392eb9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8680",
   "bill_openstates_id": "8c6a3900-4fc3-42b8-934c-25a924fe1206",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8681",
   "bill_openstates_id": "a12373d6-5237-4b7a-9186-fc6792996449",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8682",
   "bill_openstates_id": "01ba9d60-4dfc-46aa-b377-ce7469e83c66",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8684",
   "bill_openstates_id": "10974c1b-c855-4a26-8939-325982888a20",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8686",
   "bill_openstates_id": "f8d30314-06b0-4f4c-a8f0-db8fb5f43aac",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8687",
   "bill_openstates_id": "3de43a4e-71d1-4362-9ced-6d4c1642403a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8688",
   "bill_openstates_id": "bdb12b7e-27fb-45ae-ac84-92052189f899",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8689",
   "bill_openstates_id": "82259ae8-5957-4ae5-83c0-102be63394be",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8690",
   "bill_openstates_id": "60275746-e977-4d92-a6d8-9502b8f1962d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8691",
   "bill_openstates_id": "30162ef7-f4be-47a0-83fc-e00311048780",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8692",
   "bill_openstates_id": "79e511dd-49a7-422d-8c3f-8f01c1515438",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8693",
   "bill_openstates_id": "8cede3a0-d2f4-4f63-ad14-6abfe049946d",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8694",
   "bill_openstates_id": "89157983-88d1-4d69-8750-97309562de21",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8695",
   "bill_openstates_id": "28fe3032-5d8e-475b-a25f-f14c69f4572e",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8696",
   "bill_openstates_id": "dded488c-cdc6-4ad1-9024-7305734a54ae",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8697",
   "bill_openstates_id": "c4406b25-7595-4870-9db3-9399c4d6853f",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8698",
   "bill_openstates_id": "5adbbb94-d614-4113-9f26-c12b5efc983a",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8699",
   "bill_openstates_id": "8ba0dfe3-06f3-4413-84bf-adad75ea5ee4",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8700",
   "bill_openstates_id": "b0e31d38-2a3e-49b4-be15-96ab3dc646a9",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8703",
   "bill_openstates_id": "d0b1249f-6d76-4422-a8e5-5904ecbcfeaa",
   "live_url_fallback": ""
  },
  {
   "gov_id": "SR 8704",
   "bill_openstates_id": "6d8e4dc3-6caa-4a4d-aff1-f8361581b99e",
   "live_url_fallback": ""
  }
 ]
}
```
## What it writes, and what it costs
**Writes to production:** up to **8 artifact kinds x 268 bills = about 2,144 `BillArtifact` writes** to the broker (summary, pros/cons, vote yes frame, vote no frame, supporting orgs, opposing orgs, impact analysis, topics; the changelog is "not possible" for a bill with a single version, as in Texas), each one **live on write** (`BILL_ARTIFACT_REQUIRE_REVIEW` false); they **create** rows (the bills have none); **nothing is replaced and nothing is deleted.** Some `bill_opposing_orgs`/`bill_supporting_orgs` answers will be recorded as failed ("insufficient information") as in Texas: expected, not a failure of the run.
**Time (an ESTIMATE from the Mac log, not a promise):** the measured generation time for a bill with a full set of artifacts is **median 36.5 s, mean 46.5 s, 90th percentile 74 s, 99th percentile 153 s** (7,036 bills in the logs of 12-27 to 12-31). The ddp-sync pipeline runs 2 bills at a time but there is one model worker, so **expect between about 1.7 hours (2 at once) and 3.5 hours (one at a time); my planning figure is 2 to 3 hours.** The list is mostly short resolutions (median 2,796 characters), so it should be on the quick side. **Cost:** no metered cost (local model, `include_org_research` false); load: the broker's `/broker` writes at about 1 write every 3 to 5 seconds for the run's duration, **which is the load pattern that coincided with the 02:23 UTC slowdown (BROKER-1074)**: hence the stop lines.
## Gates (all must hold before the dry run; read them, do not assume)
1. **No release, restart or nginx step in flight or due** (broker, ddp-sync, api-v3, website host) and no scrape, load or archive running or due (your own list). 2. **LegBot resumed, not paused**; no other LegBot run in flight (a bill-artifact or session run: one model worker). 3. **CAMS clear** (one model job at a time). 4. **Outside the broker's import minutes** (:08 to :15 and :38 to :45 past the hour, and the :17/:47 imports if your host's clock says so): start in a quiet gap and say the start time here. 5. The website's own health is green at the start (home page and search answering normally; your numbers). 6. Ramon's words at prod, quoted in your note.
## Stop lines (prod watches; the newsletter is the next big load, a stable site matters more than this run)
**Pause LegBot (the PM runs `ddp-sync pause` on your request; a pause holds every bill still waiting for a slot, so at most the 2 bills already running finish, about 1 to 2 minutes; `ddp-sync resume` continues the run where it stopped) if EITHER trips:** (a) **website refusals in the "required" class above 3% in any 5-minute window**; (b) **the home page's p95 answer time above 3 times its pre-run baseline (read it at the gates) for 2 consecutive minutes** (my proposal for the number: use yours); also stop on (c) any broker 5xx rate above its baseline for 3 minutes, or (d) the model queue waiting more than 30 minutes for one bill (a stalled generation: do not kill a worker; read `cams-server.log`, it is the AGENTS-163 pattern). After a pause: post the numbers, do not resume without Ramon's words.
## Checks after (counts only; I read the Mac side)
(1) the result payload: **268 bills considered, 0 ensure-failed, generated and failed per type**; (2) on the broker: **how many of the 268 now have a `bill_summary` row** (expect 268; a bill with a failed summary counts as a row, tell me the failed count), and the number of rows by type and status; (3) the website's refusals and home p95 for the hour after the run ended vs the baseline. **I will read the Mac log's write acknowledgements and the replica and post a verified reply.**
## On failures
A failed or declined artifact is recorded, not retried automatically. **Do not rerun the 268.** A later `retry_failed` run on the same explicit list re-dispatches only the failed rows (SYNC-42): a separate request, after Ramon sees the counts. If the run itself ends `failed` or `partial` with an error, post the last 20 log lines (counts and error classes only).
## Not authorized by this note
Any run before Ramon's words at prod; any other state or session; the whole session; `full_sweep`; `retry_failed`; org research; a change to settings or the schedule; resuming LegBot after a stop-line pause without Ramon's words.
