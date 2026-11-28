"""SYNC-202: a changelog item the model answered as a dictionary (not a sentence) must not be printed as raw code.

The two stored shapes are the ones the Hawaii dev sample found (OPEN-668, 2026-11-28): HB 549 (provision + change) and
SB 2540 (provision only). Both changelog paths are covered: the BillArtifact path and the older bill_version.py path.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from ddp_sync.pipelines.bill_artifact_generation import (
    _bill_changelog_content_from_answer,
    _bullet_list,
)
from tests.test_bill_version_history import (
    _make_doc_source,
    _make_ingest_result,
    _make_service,
)

HB549_ITEM = {
    "provision": "the effective date in Section 4 (renumbered to Section 5)",
    "change": "The date the Act takes effect is changed from July 1, 3000, to July 31, 2050.",
}
SB2540_ITEM = {"provision": "the effective date in Section 35"}


def _content(answer: dict) -> str:
    return _bill_changelog_content_from_answer(answer, old_version_note="Introduced", new_version_note="Senate Draft 1")


def test_dictionary_with_provision_and_change_reads_as_one_sentence():
    text = _content({"sections_modified": [HB549_ITEM]})
    assert (
        "### Sections Modified\n- the effective date in Section 4 (renumbered to Section 5): "
        "The date the Act takes effect is changed from July 1, 3000, to July 31, 2050.\n"
    ) in text
    assert "{'" not in text and "'provision'" not in text


def test_dictionary_without_change_key_skips_the_missing_part():
    text = _content({"sections_modified": [SB2540_ITEM]})
    assert "### Sections Modified\n- the effective date in Section 35\n" in text
    assert "{'" not in text


def test_dictionary_in_added_and_removed_is_fixed_too():
    text = _content({"sections_added": [HB549_ITEM], "sections_removed": [SB2540_ITEM]})
    assert "### Sections Added\n- the effective date in Section 4 (renumbered to Section 5): The date" in text
    assert "### Sections Removed\n- the effective date in Section 35\n" in text
    assert "{'" not in text


def test_plain_strings_are_unchanged_exactly():
    """Acceptance 3: the text of a changelog that was already plain strings does not change. The expected text is
    written out by hand (the template as it stood before this fix), not produced by the code under test."""
    answer = {
        "sections_added": ["A new penalty provision", "A reporting duty"],
        "sections_removed": [],
        "sections_modified": ["The definitions section"],
        "policy_implications": "Tightens enforcement.",
    }
    assert _content(answer) == (
        "**From:** Introduced\n"
        "**To:** Senate Draft 1\n"
        "\n"
        "### Sections Added\n"
        "- A new penalty provision\n"
        "- A reporting duty\n"
        "\n"
        "### Sections Removed\n"
        "- None\n"
        "\n"
        "### Sections Modified\n"
        "- The definitions section\n"
        "\n"
        "### Key Policy Implications\n"
        "Tightens enforcement."
    )


def test_a_mix_of_strings_and_dictionaries_keeps_order():
    assert _bullet_list(["First", SB2540_ITEM, "Third"]) == "- First\n- the effective date in Section 35\n- Third"


def test_dictionary_with_neither_known_key_prints_its_values_not_code():
    assert _bullet_list([{"what": "A fee", "amount": "$5"}]) == "- A fee: $5"


def test_recognised_keys_present_but_empty_never_expose_an_unrelated_field():
    """pm-review: the values fallback is for a dictionary with NEITHER key, not for one whose provision/change are empty."""
    assert _bullet_list([{"provision": "", "change": None, "note": "internal"}]) == "- "
    assert _bullet_list([{"provision": "Section 2", "change": "", "note": "internal"}]) == "- Section 2"


@pytest.mark.asyncio
async def test_older_bill_version_path_reads_the_dictionary_as_a_sentence_too():
    svc = _make_service()
    mock_pipeline = AsyncMock()
    mock_pipeline.ingest_document = AsyncMock(return_value=_make_ingest_result(1))
    answer = {
        "sections_added": [],
        "sections_removed": [],
        "sections_modified": [HB549_ITEM, "The definitions section"],
        "policy_implications": "Delays the start date.",
        "insufficient_information": False,
    }
    with (
        patch("ddp_sync.ingestion.sources.webflow.WebflowSource") as MockWS,
        patch("ddp_sync.ingestion.pipeline.IngestionPipeline", return_value=mock_pipeline),
        patch(
            "ddp_sync.services.legbot_client.dispatch_bill_changelog",
            new=AsyncMock(return_value={"answer": answer, "backend": "claude"}),
        ),
    ):
        MockWS.return_value._process_bill_pdf = AsyncMock(return_value=_make_doc_source("Old bill text " * 50))
        await svc._generate_and_ingest_changelog(
            webflow_id="webflow123",
            bill_title="HB 549",
            bill_slug="hb-549",
            jurisdiction="HI",
            old_version={
                "text_url": "https://example.gov/old.pdf",
                "media_type": "application/pdf",
                "version_date": "2026-03-01",
                "version_note": "House Draft 3",
            },
            new_version_date="2026-05-20",
            new_version_note="Senate Draft 1",
            new_content="New bill text " * 50,
        )
    content = mock_pipeline.ingest_document.call_args.kwargs["content"]
    assert "- the effective date in Section 4 (renumbered to Section 5): The date the Act takes effect" in content
    assert "- The definitions section" in content
    assert "{'" not in content
