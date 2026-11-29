"""Tests for scripts/release.py: SemVer, version agreement, eval pairing, and the release target."""

from __future__ import annotations

import importlib.util
import itertools
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_release():
    spec = importlib.util.spec_from_file_location("release", ROOT / "scripts/release.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RELEASE = load_release()


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def make_marketplace(root: Path, versions: dict[str, tuple[str, str]]) -> None:
    entries = []
    for name, (plugin_version, entry_version) in versions.items():
        write_json(root / f"plugins/{name}/.claude-plugin/plugin.json", {"name": name, "version": plugin_version})
        entries.append({"name": name, "source": f"./plugins/{name}", "version": entry_version})
    write_json(root / ".claude-plugin/marketplace.json", {"name": "fixture", "version": "0.1.0", "plugins": entries})


class SemverTest(unittest.TestCase):
    def test_rejects_invalid(self):
        for text in ["v1.2.3", "01.2.3", "1.2", "1.2.3-", "1.2.3.4", "", "1.2.3-01", "1.2.3+", "1.0.0\n", "\u0661.0.0"]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                RELEASE.parse_semver(text)

    def test_accepts_valid(self):
        version = RELEASE.parse_semver("1.0.0-alpha.1+build.5")
        self.assertEqual((version.major, version.minor, version.patch), (1, 0, 0))
        self.assertEqual(version.prerelease, ("alpha", "1"))
        self.assertEqual(version.build, ("build", "5"))
        for text in ["0.0.0", "10.20.30", "1.0.0-0.3.7", "1.0.0+20130313144700"]:
            with self.subTest(text=text):
                RELEASE.parse_semver(text)

    def test_rule_11_chain(self):
        chain = ["1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-alpha.beta", "1.0.0-beta", "1.0.0-beta.2", "1.0.0-beta.11", "1.0.0-rc.1", "1.0.0"]
        versions = [RELEASE.parse_semver(text) for text in chain]
        for lower, higher in itertools.pairwise(versions):
            with self.subTest(lower=lower, higher=higher):
                self.assertTrue(RELEASE.precedes(lower, higher))
                self.assertFalse(RELEASE.precedes(higher, lower))

    def test_numeric_fields_compare_as_numbers(self):
        self.assertTrue(RELEASE.precedes(RELEASE.parse_semver("1.9.0"), RELEASE.parse_semver("1.10.0")))
        self.assertTrue(RELEASE.precedes(RELEASE.parse_semver("0.4.9"), RELEASE.parse_semver("0.5.0")))
        self.assertFalse(RELEASE.precedes(RELEASE.parse_semver("0.5.0"), RELEASE.parse_semver("0.5.0")))

    def test_build_metadata_is_ignored(self):
        a, b = RELEASE.parse_semver("1.0.0+a"), RELEASE.parse_semver("1.0.0+b")
        self.assertFalse(RELEASE.precedes(a, b))
        self.assertFalse(RELEASE.precedes(b, a))


class VersionAgreementTest(unittest.TestCase):
    def test_fixture_reads_both_versions(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_marketplace(Path(tmp), {"one": ("1.0.0", "1.0.0"), "two": ("2.0.0", "2.1.0")})
            rows = RELEASE.plugin_versions(Path(tmp))
        self.assertEqual(rows, [("one", "1.0.0", "1.0.0"), ("two", "2.0.0", "2.1.0")])

    def test_disagreeing_fixture_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_marketplace(Path(tmp), {"one": ("1.0.0", "1.0.0"), "two": ("2.0.0", "2.1.0")})
            disagreeing = [name for name, plugin, entry in RELEASE.plugin_versions(Path(tmp)) if plugin != entry]
        self.assertEqual(disagreeing, ["two"])

    def test_real_repository_agrees(self):
        rows = RELEASE.plugin_versions(ROOT)
        self.assertTrue(rows)
        for name, plugin_version, entry_version in rows:
            with self.subTest(plugin=name):
                self.assertEqual(plugin_version, entry_version)
                RELEASE.parse_semver(plugin_version)
                RELEASE.parse_semver(entry_version)


if __name__ == "__main__":
    unittest.main()
