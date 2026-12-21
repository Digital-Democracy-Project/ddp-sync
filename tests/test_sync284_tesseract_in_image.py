"""SYNC-284: the ddp-sync image carries tesseract and only the language data openstates-core uses.

openstates-core's text step runs `tesseract <page> stdout -l eng` (openstates/fulltext/ocr.py, LANGUAGE = "eng") on scanned
PDFs, inside this image (cloud_loader.py's import). Until SYNC-284 the Dockerfile did not install it: prod added it by hand
after each restart, and a recreate lost it. These guards read the real Dockerfile's FINAL stage (the one that runs); the
real `docker build` and `tesseract --version` check are run by hand on the test VM, as for SYNC-180.
"""

from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOCKERFILE = (ROOT / "infrastructure" / "Dockerfile").read_text()
LANGUAGES_USED = {"eng"}  # openstates.fulltext.ocr.LANGUAGE; add a language here only when that constant changes


def _without_comments(text: str) -> str:
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))


def _final_stage(text: str = DOCKERFILE) -> str:
    """The runtime stage, comment lines dropped (a commented-out install or check must not satisfy a guard)."""
    return _without_comments(text[text.index("FROM python:3.11-slim-bookworm AS app"):])


def _apt_packages(text: str) -> list[str]:
    """Every package named by an `apt-get install` RUN in `text` (backslash-newlines joined, options dropped)."""
    joined = text.replace("\\\n", " ")
    found: list[str] = []
    for line in joined.splitlines():
        match = re.search(r"apt-get install\s+(.*?)(?:&&|$)", line)
        if match:
            found += [word for word in match.group(1).split() if not word.startswith("-")]
    return found


def _violations(text: str) -> list[str]:
    stage = _final_stage(text)
    packages = _apt_packages(stage)
    problems = []
    if "tesseract-ocr" not in packages:
        problems.append("tesseract-ocr is not installed in the final stage")
    languages = {p[len("tesseract-ocr-"):] for p in packages if p.startswith("tesseract-ocr-")}
    if "eng" not in languages:
        problems.append("tesseract-ocr-eng is not installed in the final stage")
    if languages - LANGUAGES_USED:
        problems.append(f"language data not used by the code: {sorted(languages - LANGUAGES_USED)}")
    if any(p.startswith("tesseract") and p not in {"tesseract-ocr"} and not p.startswith("tesseract-ocr-") for p in packages):
        problems.append("an unexpected tesseract package")
    if "tesseract --version" not in stage or "--list-langs" not in stage:
        problems.append("the build does not check `tesseract --version` and the eng data")
    return problems


def test_the_final_stage_installs_tesseract_and_only_english_data():
    assert _violations(DOCKERFILE) == []


def test_it_is_one_lean_layer_with_the_build_check():
    stage = _final_stage()
    install = stage[stage.index("RUN apt-get update && apt-get install"):]
    install = install[:install.index("\n\n")].replace("\\\n", " ")
    assert "--no-install-recommends" in install and "rm -rf /var/lib/apt/lists/*" in install
    # the check sits in the same RUN as the install, after the lists are cleaned: a missing binary stops the build
    assert install.index("rm -rf /var/lib/apt/lists/*") < install.index("tesseract --version")
    assert "tesseract --list-langs | grep -qx eng" in install
    assert "libgdal32" in install and "poppler-utils" in install, "the existing packages stay in the same layer"


def test_the_builder_stage_is_left_alone():
    builder = DOCKERFILE[:DOCKERFILE.index("FROM python:3.11-slim-bookworm AS app")]
    assert not [p for p in _apt_packages(builder) if p.startswith("tesseract")]


def test_mutant_line_removed_fails():
    mutant = DOCKERFILE.replace(" tesseract-ocr tesseract-ocr-eng", "")
    assert mutant != DOCKERFILE
    problems = _violations(mutant)
    assert "tesseract-ocr is not installed in the final stage" in problems
    assert "tesseract-ocr-eng is not installed in the final stage" in problems


def test_mutant_english_data_removed_fails():
    mutant = DOCKERFILE.replace(" tesseract-ocr-eng", "")
    assert any("tesseract-ocr-eng" in p for p in _violations(mutant))


def test_mutant_extra_language_fails():
    mutant = DOCKERFILE.replace("tesseract-ocr-eng", "tesseract-ocr-eng tesseract-ocr-spa")
    assert any("spa" in p for p in _violations(mutant))


def test_mutant_build_check_removed_fails():
    mutant = DOCKERFILE.replace("    && tesseract --version \\\n    && tesseract --list-langs | grep -qx eng\n", "\n")
    assert mutant != DOCKERFILE
    assert any("does not check" in p for p in _violations(mutant))


def test_mutant_commented_out_install_and_check_fail():
    mutant = DOCKERFILE.replace("        libgdal32 poppler-utils git tesseract-ocr tesseract-ocr-eng \\\n",
                                "        libgdal32 poppler-utils git \\\n#       tesseract-ocr tesseract-ocr-eng \\\n")
    assert mutant != DOCKERFILE and len(_violations(mutant)) >= 2
    mutant = DOCKERFILE.replace("    && tesseract --version \\\n    && tesseract --list-langs | grep -qx eng\n",
                                "#   && tesseract --version\n#   && tesseract --list-langs | grep -qx eng\n")
    assert mutant != DOCKERFILE and any("does not check" in p for p in _violations(mutant))
