"""SYNC-214 (OPEN-896): `**new law**` markers in a state's stored bill text never reach the knowledge-base embedding.

The rule keys on the marker, never on a state. The proof the ticket asks for: markers are stripped; a lone asterisk and text
with no marker come back unchanged; a bill with no markers embeds byte for byte what it did before; and a re-extract that
ADDS markers to a version already embedded does not re-embed it (the text hash is that of the plain text)."""

from __future__ import annotations

import hashlib
import random

import pytest

from ddp_sync.pipelines import knowledge_base_embedding as kb
from tests.test_knowledge_base_embedding import (  # noqa: F401 -- _manifest is the file's autouse fixture
    OCD,
    _bill,
    _embedder,
    _manifest,
    _version,
)

strip = kb.strip_new_law_markers


# --- the helper ------------------------------------------------------------------------------------------------------------


def test_a_marker_is_removed_and_its_words_are_kept():
    assert strip("The Authority **may not impose civil penalties** before July 1.") == (
        "The Authority may not impose civil penalties before July 1.")


def test_several_markers_in_one_line_and_across_lines_are_all_removed():
    assert strip("**one** two **three four**\nfive **six**") == "one two three four\nfive six"


def test_adjacent_markers_each_lose_their_asterisks_and_keep_the_space_between():
    assert strip("**a** **b**") == "a b"


def test_a_marker_may_run_across_a_single_line_wrap():
    assert strip("keep **new words that\nwrap here** keep") == "keep new words that\nwrap here keep"


def test_a_marker_never_crosses_a_paragraph_break():
    text = "**opened here\n\nand a later closer** stays"
    assert strip(text) == text  # the opener is a lone `**`; the later `**` has nothing to close, so nothing is touched


def test_a_paragraph_break_drops_only_the_unclosed_opener_not_the_markers_after_it():
    assert strip("**unclosed\n\nthen **real marker** here") == "**unclosed\n\nthen real marker here"


def test_a_blank_line_made_of_spaces_is_still_a_paragraph_break():
    text = "**opened\n   \nclosed**"
    assert strip(text) == text


def test_a_marker_never_crosses_a_crlf_paragraph_break():
    text = "**first\r\n\r\nsecond**"
    assert strip(text) == text


def test_a_crlf_blank_line_made_of_spaces_is_a_paragraph_break_and_later_markers_still_strip():
    assert strip("**opened\r\n  \r\nthen **real** here") == "**opened\r\n  \r\nthen real here"


def test_a_marker_may_run_across_a_single_crlf_line_wrap():
    assert strip("keep **new words that\r\nwrap here** keep") == "keep new words that\r\nwrap here keep"


@pytest.mark.parametrize("text", [
    "no markers at all",
    "a single * star and 5 * 3 and a * b",
    "a lone ** here and another ** there",       # next to spaces: not a marker
    "**\n**",                                    # newlines are spaces too
    "trailing **",
    "** leading space",
    "** a space after the opener, then a word**",   # an opener is never followed by a space
    "triple ***x*** stars",                      # three in a row is not our marker
    "four stars **** together",
    "",
])
def test_lone_asterisks_and_text_without_markers_are_unchanged(text):
    assert strip(text) == text


def test_text_without_markers_comes_back_as_the_same_string_not_a_copy():
    text = "x" * 5000 + " * y"
    assert strip(text) is text


def test_a_second_double_star_next_to_a_space_does_not_close_the_marker():
    assert strip("**a ** b**") == "a ** b"


def test_no_text_is_lost_whatever_words_are_marked():
    """The no-loss proof, built independently of the helper: take plain text, wrap random disjoint runs of its words in
    markers, and stripping must give the plain text back exactly."""
    rng = random.Random(214)
    words = ["Section", "8.", "The", "Authority", "may", "not", "impose", "civil", "penalties", "under", "ORS", "441.792",
             "(3)", "shall", "be", "paid", "into", "the", "Fund;", "and", "5", "of", "it,", "or", "$2", "million."]
    for _ in range(300):
        plain_words = [rng.choice(words) for _ in range(rng.randint(1, 60))]
        marked, i = [], 0
        while i < len(plain_words):
            if rng.random() < 0.3:
                run = plain_words[i:i + rng.randint(1, 5)]
                marked.append("**" + " ".join(run) + "**")
                i += len(run)
            else:
                marked.append(plain_words[i])
                i += 1
        plain, with_markers = " ".join(plain_words), " ".join(marked)
        assert strip(with_markers) == plain


def test_many_lone_double_stars_are_scanned_in_linear_time():
    text = "a ** b " * 100000  # 700,000 characters, every `**` is next to a space
    assert strip(text) == text


def test_many_openers_abandoned_at_paragraph_breaks_are_scanned_in_linear_time():
    text = "**opened\n\n" * 60000  # every opener is dropped at the blank line; nothing is ever closed
    assert strip(text) == text


def test_a_huge_unclosed_marker_is_left_alone():
    text = "**" + "word " * 400000  # one opener, no closer, 2 million characters
    assert strip(text) == text


# --- the embedding step ----------------------------------------------------------------------------------------------------


def test_version_text_strips_the_markers_from_a_classifiable_versions_text():
    v = _version(11, "Introduced", "introduced", 0, "The **new** words")
    assert kb.version_text(v) == "The new words"


def test_version_text_strips_the_markers_from_a_stage_unknown_versions_text():
    v = _version(11, "Odd note", "unknown", None, "The **new** words", unknown=True)
    assert kb.version_text(v) == "The new words"


def test_version_text_returns_markerless_text_exactly_as_stored():
    text = "plain text * with a star\nand a second line  "
    assert kb.version_text(_version(11, "Introduced", "introduced", 0, text)) == text
    assert kb.version_text(_version(11, "Odd", "unknown", None, text, unknown=True)) == text
    assert kb.version_text({"links": []}) == ""


PLAIN = ("Section 8. The Oregon Health Authority may not impose civil penalties under ORS 441.792 for violations that "
         "occur before July 1, 2030. ") * 6
MARKED = ("Section 8. The Oregon Health Authority **may not impose civil penalties** under ORS 441.792 for violations that "
          "**occur before July 1, 2030.** ") * 6


def _plain_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]  # the helper's hash rule, written out independently


@pytest.mark.asyncio
async def test_the_embedded_text_and_its_hash_are_those_of_the_plain_text():
    emb, redis, pipe = _embedder()
    await emb.embed_bill(OCD, "or", _bill([_version(11, "Introduced", "introduced", 0, MARKED)]), kb.EmbedScope())

    assert [c[1] for c in pipe.calls] == [PLAIN]  # the vectors never see an asterisk
    assert redis.versions[OCD]["documents"]["11"]["text_hash"] == _plain_hash(PLAIN)


@pytest.mark.asyncio
async def test_a_bill_with_no_markers_embeds_byte_for_byte_what_it_did_before():
    text = "Introduced text. " * 40 + "a * star, 5 * 3."
    emb, redis, pipe = _embedder()
    await emb.embed_bill(OCD, "fl", _bill([_version(11, "Introduced", "introduced", 0, text)]), kb.EmbedScope())

    assert [c[1] for c in pipe.calls] == [text]
    assert redis.versions[OCD]["documents"]["11"]["text_hash"] == _plain_hash(text)


@pytest.mark.asyncio
async def test_a_reextract_that_adds_markers_to_an_embedded_version_writes_nothing():
    emb, redis, pipe = _embedder()
    await emb.embed_bill(OCD, "or", _bill([_version(11, "Introduced", "introduced", 0, PLAIN)]), kb.EmbedScope())
    assert pipe.keys == [f"bill-text:{OCD}:11"]

    cached = redis.versions[OCD]  # what the next pass reads back
    emb2, _, pipe2 = _embedder(redis=redis)
    stats = await emb2.embed_bill(OCD, "or", _bill([_version(11, "Introduced", "introduced", 0, MARKED)]), kb.EmbedScope())

    assert pipe2.calls == [] and stats["documents"] == 0 and stats["undone"] == []
    assert redis.versions[OCD]["documents"]["11"]["text_hash"] == cached["documents"]["11"]["text_hash"]


@pytest.mark.asyncio
async def test_a_change_in_the_words_still_re_embeds_when_markers_are_present():
    emb, redis, _ = _embedder()
    await emb.embed_bill(OCD, "or", _bill([_version(11, "Introduced", "introduced", 0, PLAIN)]), kb.EmbedScope())
    emb2, _, pipe2 = _embedder(redis=redis)
    changed = MARKED.replace("civil penalties", "criminal penalties")
    await emb2.embed_bill(OCD, "or", _bill([_version(11, "Introduced", "introduced", 0, changed)]), kb.EmbedScope())

    assert [c[1] for c in pipe2.calls] == [PLAIN.replace("civil penalties", "criminal penalties")]


@pytest.mark.asyncio
async def test_a_diff_is_still_embedded_verbatim():
    """Scope, pinned on purpose: core strips markers before it diffs (OPEN-1045), so a stored diff is not touched here."""
    diff = "--- a\n+++ b\n" + "@@ change @@\n+a **kept** line\n" * 10
    emb, _, pipe = _embedder()
    await emb.embed_bill(
        OCD, "or", _bill([_version(11, "Introduced", "introduced", 0, PLAIN, diff=diff)]), kb.EmbedScope(diffs=True))

    assert [c[1] for c in pipe.calls if c[0].startswith("bill-version-diff")] == [diff]
