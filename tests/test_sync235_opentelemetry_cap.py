"""SYNC-235: opentelemetry-api 1.46.0 made every request return 500 on the 12-04 image
(TypeError: get_logger() takes 1 positional argument but 3 ..., fastapi/telemetry/_asgi.py:332).
The Dockerfile installs ddp-sync with `pip install .`, so the cap has to live in pyproject.toml."""

import re
import unittest
from importlib import metadata
from pathlib import Path

from packaging.specifiers import SpecifierSet
from packaging.version import Version

PYPROJECT = Path(__file__).resolve().parents[1] / "pyproject.toml"


def _version(text: str) -> tuple:
    return tuple(int(p) for p in re.findall(r"\d+", text)[:3])


class OpenTelemetryCapTest(unittest.TestCase):
    def _spec(self) -> str:
        found = re.search(
            r'^\s*"opentelemetry-api([^"]*)"', PYPROJECT.read_text(), re.M
        )
        self.assertIsNotNone(
            found, "pyproject.toml must pin opentelemetry-api (SYNC-235)"
        )
        return found.group(1)

    def test_pyproject_spec_allows_1_45_3_and_refuses_1_46_0_and_later(self):
        spec = SpecifierSet(self._spec())
        self.assertIn(Version("1.45.3"), spec)
        for bad in ("1.46.0", "1.46.1", "1.47.0", "2.0.0"):
            self.assertNotIn(
                Version(bad), spec, f"{bad} must not be installable (SYNC-235)"
            )
        self.assertNotIn(Version("1.45.2"), spec)

    def test_installed_version_is_inside_the_cap(self):
        try:
            installed = metadata.version("opentelemetry-api")
        except metadata.PackageNotFoundError:
            self.skipTest("opentelemetry-api is not installed in this environment")
        self.assertLess(_version(installed), (1, 46, 0))
