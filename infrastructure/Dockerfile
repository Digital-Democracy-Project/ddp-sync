# OPEN-193: containerizes ddp-sync, following ddp-broker-py's own
# infra/docker/Dockerfile.broker pattern (non-root "python" user, pip install from a plain
# requirements-style install, gunicorn/uvicorn as the final CMD) so all three services on this
# host end up managed the same way.
#
# OPEN-248: cloud_loader.py's import step shells out to `os-update` (openstates-core's CLI),
# which needs its own Python 3.13 + openstates-core/openstates-scrapers environment -- a
# separate toolchain from ddp-sync's own Python 3.11 app (3.9 until OPEN-515, 2026-11-13, when
# upstream OpenStates and ddp-open-states' requirements-openstates.txt moved to 3.13). This used to be
# satisfied by bind-mounting the EC2 host's own /opt/ddp-open-states venv into this container,
# but that venv's own python binary is a symlink to the HOST's system interpreter, which
# doesn't exist inside this image at all -- found live 2026-09-02, "FileNotFoundError:
# os-update", plus a real risk of a glibc/shared-library mismatch even if the binary itself
# were bind-mounted directly. The whole point of Docker is that the image carries its own
# runtime, not one borrowed from whatever host happens to run it -- so this toolchain is now
# built INTO the image, in its own stage, exactly like the root ddp-open-states Dockerfile
# already does it for the Fargate scraper image (same two-stage builder pattern, same GitHub
# PAT secret mount, same editable openstates-core install). The builder stage below is pinned
# to bookworm (matching this file's own final-stage Debian release) specifically so the
# self-contained venv it produces is glibc-compatible with the image it gets copied into --
# using a DIFFERENT Debian release for builder vs. final would silently reproduce this exact
# bug one layer down.

FROM python:3.13-slim-bookworm AS openstates-builder

# git: clones the two forks below. build-essential/libxml2-dev/libxslt-dev/libssl-dev: in case
# a package in requirements-openstates.txt (lxml, cryptography) has no prebuilt wheel for this
# platform and falls back to a source build. Mirrors ddp-open-states' own root Dockerfile
# exactly -- see that file's own comments for the reasoning behind each choice here.
RUN apt-get update && apt-get install -y --no-install-recommends \
        git build-essential libxml2-dev libxslt1-dev libssl-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build

# requirements-openstates.txt lives in the SEPARATE ddp-open-states repo, not this one --
# reached via BuildKit's additional build context (docker-compose.prod.yml's
# `additional_contexts: openstates=/opt/ddp-open-states`, matching that same absolute path
# OPENSTATES_ROOT already points at below), not a duplicated copy of the file in this repo.
# Duplicating a ~150-line pinned-dependency file that already has exactly one owner is the
# kind of drift this project has been careful to avoid elsewhere; referencing the real file
# directly, on the one host layout this image is actually built on, avoids it entirely.
COPY --from=openstates requirements-openstates.txt .
RUN python3 -m venv /opt/venv-openstates \
    && /opt/venv-openstates/bin/pip install --no-cache-dir 'pip<24.1' \
    && /opt/venv-openstates/bin/pip install --no-cache-dir --no-deps -r requirements-openstates.txt

# venv's own bin/python3 is an ABSOLUTE symlink to the generic /usr/local/bin/python3 -- fine
# within this builder stage alone, where that name unambiguously means python3.13. Confirmed
# live: copied as-is into the final (python:3.11-slim-bookworm) stage, it silently resolves
# through THAT image's own pre-existing /usr/local/bin/python3 -> python3.11 instead (the
# generic name is already claimed there) -- worse than a clean crash, os-update partially
# starts under the wrong Python entirely, then fails with "No module named 'openstates'"
# since 3.11 doesn't share the toolchain's site-packages (found when the toolchain was 3.9).
# Repointing these three symlinks at the unambiguous, version-specific /usr/local/bin/python3.13 (also copied into the final stage
# below, at that exact same path) makes the venv correct regardless of whatever OTHER Python
# install coexists alongside it.
RUN rm -f /opt/venv-openstates/bin/python3 /opt/venv-openstates/bin/python3.13 /opt/venv-openstates/bin/python \
    && ln -s /usr/local/bin/python3.13 /opt/venv-openstates/bin/python3.13 \
    && ln -s python3.13 /opt/venv-openstates/bin/python3 \
    && ln -s python3 /opt/venv-openstates/bin/python

# Cloned via a BuildKit secret (a GitHub PAT) so the credential is never written into an image
# layer, exactly as the root Dockerfile's own builder stage does it. .git removed in this same
# layer, before it can ever occupy a final-image layer -- see that file's own comment for why
# that matters (a `git clone` URL embeds the token in .git/config, and the secret mount alone
# does not keep it out of the checkout it produces).
#
# SYNC-180: core is fetched at DDP_CORE_SHA, the commit the live scrapers image was built from
# (its /opt/openstates-core/DDP_CORE_COMMIT), never "main at build time". cloud_loader.py's
# import (os-update) runs on this copy, so a ddp-sync built at another moment imported with an
# older core than the image scraped with (found 2026-11-18: 44c3b8dc, v62's, while v65 was live;
# none of the newer state rules or the Oregon joint-committee lookup applied on load). No default,
# the same as api-v3's deploy/Dockerfile.ddp (OPEN-586): a build without a full 40-character
# commit stops here. The commit is written to /opt/openstates-core/DDP_CORE_COMMIT, the same
# record the scrapers image keeps, so ddp-open-states' check-core-pin-drift.py --sync-container
# can compare it with the image's.
#
# SYNC-188: scrapers the same way, at DDP_SCRAPERS_SHA (no default, a full commit), never "main at build time". On
# 2026-11-23 a rebuild at an approved core picked up scrapers main, which by then imported openstates.utils.tls (core
# 58205e01 or later) while the pinned core was 9157b6b5: every cloud load failed with ModuleNotFoundError. The commit is
# written to /opt/openstates-scrapers/DDP_SCRAPERS_COMMIT, which check-core-pin-drift.py --sync-container reports.
ARG DDP_CORE_SHA
ARG DDP_SCRAPERS_SHA
RUN --mount=type=secret,id=github_token \
    { [ "${#DDP_CORE_SHA}" -eq 40 ] && [ -z "$(printf '%s' "${DDP_CORE_SHA}" | tr -d 0-9a-f)" ]; } \
       || { echo "DDP_CORE_SHA must be the scrapers image's full core commit (40 hex), got '${DDP_CORE_SHA}'" >&2; exit 1; } && \
    { [ "${#DDP_SCRAPERS_SHA}" -eq 40 ] && [ -z "$(printf '%s' "${DDP_SCRAPERS_SHA}" | tr -d 0-9a-f)" ]; } \
       || { echo "DDP_SCRAPERS_SHA must be the scrapers image's full scrapers commit (40 hex), got '${DDP_SCRAPERS_SHA}'" >&2; exit 1; } && \
    TOKEN=$(cat /run/secrets/github_token) && \
    git init -q /opt/openstates-core && \
    git -C /opt/openstates-core fetch -q --depth 1 \
        "https://x-access-token:${TOKEN}@github.com/Digital-Democracy-Project/openstates-core.git" \
        "$DDP_CORE_SHA" && \
    git -C /opt/openstates-core checkout -q FETCH_HEAD && \
    git -C /opt/openstates-core rev-parse HEAD > /opt/openstates-core/DDP_CORE_COMMIT && \
    [ "$(cat /opt/openstates-core/DDP_CORE_COMMIT)" = "$DDP_CORE_SHA" ] && \
    echo "DDP openstates-core: ${DDP_CORE_SHA}" && \
    git init -q /opt/openstates-scrapers && \
    git -C /opt/openstates-scrapers fetch -q --depth 1 \
        "https://x-access-token:${TOKEN}@github.com/Digital-Democracy-Project/openstates-scrapers.git" \
        "$DDP_SCRAPERS_SHA" && \
    git -C /opt/openstates-scrapers checkout -q FETCH_HEAD && \
    git -C /opt/openstates-scrapers rev-parse HEAD > /opt/openstates-scrapers/DDP_SCRAPERS_COMMIT && \
    [ "$(cat /opt/openstates-scrapers/DDP_SCRAPERS_COMMIT)" = "$DDP_SCRAPERS_SHA" ] && \
    echo "DDP openstates-scrapers: ${DDP_SCRAPERS_SHA}" && \
    rm -rf /opt/openstates-core/.git /opt/openstates-scrapers/.git

# Editable install for openstates-core only -- DDP's patches take effect this way, exactly as
# the root Dockerfile's own venv does it. openstates-scrapers is deliberately NOT pip-installed
# (see PYTHONPATH below and the root Dockerfile's own note on why an editable install of that
# package fails outright).
RUN /opt/venv-openstates/bin/pip install --no-cache-dir --no-deps -e /opt/openstates-core

# SYNC-188: a scrapers commit that needs a newer core than DDP_CORE_SHA must stop the build, not reach a restart. This
# runs ddp-open-states' check-scraper-imports.sh (OPEN-125, the one import check; do not add a second) against the pair
# just installed: it imports every state's package as os-update does and exits 1 on any ModuleNotFoundError (on
# 2026-11-23's pair, 52 of 56 states failed on openstates.utils.tls). Every state rather than `import scrapers.utils`
# alone, so a core feature that only one state's scraper uses also stops the build. A state missing only a credential
# (dc) passes.
COPY --from=openstates check-scraper-imports.sh /build/check-scraper-imports.sh
RUN IMPORT_CHECK_VENV=/opt/venv-openstates IMPORT_CHECK_SCRAPERS_DIR=/opt/openstates-scrapers \
    bash /build/check-scraper-imports.sh


FROM python:3.11-slim-bookworm AS app

LABEL description="ddp-sync"

# libgdal32: os-update --import loads Django, which eagerly imports django.contrib.gis at
# startup (a GIS-enabled model field somewhere in openstates-core's schema) -- that module
# loads libgdal via ctypes at IMPORT time, not something a Python dependency pin can satisfy.
# Found missing by actually running a real --import here (2026-09-02): "Could not find the
# GDAL library ... Is GDAL installed?" -- runtime-only (ctypes.util.find_library(), not a
# build-time link), so the bare runtime package is enough; no -dev headers or CLI tools needed.
#
# poppler-utils: provides `pdftotext`, invoked as a subprocess at RUNTIME -- the root
# ddp-open-states Dockerfile's own final stage added this 2026-08-29 for spatula (fl/bills.py's
# SubjectPDF page, openstates-scrapers), after a real FL scrape hit FileNotFoundError:
# 'pdftotext'. This file's own header comment claims to mirror that Dockerfile "exactly," but
# never actually carried this package over -- found live 2026-09-09 running refresh-extraction
# (openstates-core's general PDF text-extraction path, a different caller of the same missing
# binary) against RDS from a container built off this file: every PDF-sourced document refused
# unconditionally, `[Errno 2] No such file or directory: 'pdftotext'`, indistinguishable from a
# real extractor regression until traced back to this missing binary. Not a build-time
# dependency either, so it belongs here, not the builder stage above.
#
# git: `run_people_refresh_job()` (openstates_scrape.py) shells out to run-people-refresh.sh,
# which does a real `git pull --ff-only` against the openstates/people checkout at RUNTIME --
# a separate need from the builder stage's own `git clone` of openstates-core/
# openstates-scrapers at build time (line ~29 above). Found live 2026-09-13 (OPEN-285): every
# run of this job failed instantly, `exit_code_127`, `git: command not found` -- same class of
# gap as libgdal32/poppler-utils above, a build-stage-only dependency assumption that turned out
# to also be needed here, for a different runtime reason each time.
#
# tesseract-ocr + tesseract-ocr-eng: the OCR program and its English data, run as a subprocess by openstates-core's text
# step (openstates/fulltext/ocr.py, `tesseract <page> stdout -l eng --psm ...`, LANGUAGE = "eng") to read scanned,
# image-only PDFs (SYNC-284). The same toolchain (os-update, above) runs inside this container, and prod's read of 2026-12-21 is that OCR of scans needs it here. Found missing 2026-12-21:
# the EC2 container had it only because prod had installed it BY HAND after a restart, so every recreate lost it and a
# scan stayed an empty row until someone repeated the step. Same two packages as ddp-open-states' scrapers image
# (its OPEN-1642). Debian's tesseract-ocr also pulls tesseract-ocr-osd (orientation data, ~10 MB, unused: no --psm 0
# call), not a third language; no other tessdata package is installed, so do not add one. `pdftoppm`, also needed,
# comes with poppler-utils above. The line after the apt layer fails the build if the binary or the data is missing.
RUN apt-get update && apt-get install -y --no-install-recommends \
        libgdal32 poppler-utils git tesseract-ocr tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/* \
    && tesseract --version \
    && tesseract --list-langs | grep -qx eng

ENV PYTHONUNBUFFERED=1

ARG UID=1000
ARG GID=1000

RUN groupadd -g "${GID}" python \
    && useradd --create-home --no-log-init -u "${UID}" -g "${GID}" python

RUN mkdir -p /app && chown -R python:python /app

# OPEN-248: the bundled openstates toolchain, copied in before switching to the non-root
# "python" user below -- matching the root ddp-open-states Dockerfile's own final stage,
# which copies its equivalent /opt/venv the same way, before its own USER switch, with no
# extra chown needed (a standard venv/pip install is world-readable+executable by default).
#
# The venv alone is not enough: its own bin/python3.13 is a symlink back to whatever created
# it (the builder stage's SYSTEM python3.13), which does not exist anywhere in this final
# image at all -- confirmed live: without also bringing that system install over, the
# symlink silently resolved to THIS image's own python3.11 instead (worse than a clean
# crash -- it partially started, then failed with "No module named 'openstates'", since
# 3.11 doesn't share the toolchain's site-packages). These three paths are additive, not
# overwrites -- python3.13-named files/dirs never collide with this image's own python3.11-named ones.
COPY --from=openstates-builder /usr/local/bin/python3.13 /usr/local/bin/python3.13
COPY --from=openstates-builder /usr/local/lib/python3.13 /usr/local/lib/python3.13
COPY --from=openstates-builder /usr/local/lib/libpython3.13.so.1.0 /usr/local/lib/libpython3.13.so.1.0
COPY --from=openstates-builder /opt/venv-openstates /opt/venv-openstates
COPY --from=openstates-builder /opt/openstates-core /opt/openstates-core
COPY --from=openstates-builder /opt/openstates-scrapers /opt/openstates-scrapers

# pm-review: PYTHONPATH pointing at openstates-scrapers must not leak into ddp-sync's OWN
# Python 3.11 app -- a bare `ENV PYTHONPATH=...` here would apply to every process in this
# image, this one included. Checked live that nothing in ddp-sync's own source or the
# openstates-scrapers top-level package names (two-letter state codes, "utils", "config",
# "usa") actually collides today, but "checked safe today" isn't the same guarantee as
# "structurally can't leak" -- a thin wrapper scopes it correctly by construction: exported
# only inside this script's own exec, never touching ddp-sync's own already-running
# environment. openstates-scrapers is deliberately NOT pip-installed (its pyproject.toml's
# pre-poetry-core backend has no PEP 660 editable-install support, per the root Dockerfile's
# own note), so its scrapers/ subdirectory is pointed at this way instead of an install.
RUN printf '#!/bin/sh\nexport PYTHONPATH=/opt/openstates-scrapers/scrapers\nexec /opt/venv-openstates/bin/os-update "$@"\n' \
        > /opt/venv-openstates/bin/os-update-wrapper \
    && chmod +x /opt/venv-openstates/bin/os-update-wrapper

# cloud_loader.py's _run_import() does `os.environ.get("OS_UPDATE", "os-update")` with no
# explicit `env=` override on its own subprocess.Popen call, so it inherits this container's
# full environment -- this is what actually makes that inherited environment point at the
# bundled toolchain rather than a bare, unresolvable "os-update" PATH lookup.
ENV OS_UPDATE=/opt/venv-openstates/bin/os-update-wrapper

USER python
WORKDIR /app

ENV PATH="${PATH}:/home/python/.local/bin"

# No lock file (pyproject.toml is the only dependency source, see PRIMITIVES.md/README) --
# installed straight from it rather than a generated requirements.txt, matching how this repo
# is actually installed for local dev (`pip install -e .`).
COPY --chown=python:python pyproject.toml /app/pyproject.toml
COPY --chown=python:python src/ /app/src/
RUN pip install --no-cache-dir --user .

EXPOSE 8001

CMD ["python3", "-m", "uvicorn", "ddp_sync.app:app", "--host", "0.0.0.0", "--port", "8001", "--workers", "1"]
