"""Tests for scripts/release.py: SemVer, version agreement, eval pairing, and the release target."""

from __future__ import annotations

import importlib.util
import itertools
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_release():
    spec = importlib.util.spec_from_file_location("release", ROOT / "scripts/release.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RELEASE = load_release()


def load_recorder():
    path = ROOT / "plugins/adoption-profile-writing/evals/record_eval.py"
    spec = importlib.util.spec_from_file_location("record_eval", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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


GIT_ENV = {
    **os.environ,
    "GIT_CONFIG_COUNT": "2",
    "GIT_CONFIG_KEY_0": "commit.gpgsign",
    "GIT_CONFIG_VALUE_0": "false",
    "GIT_CONFIG_KEY_1": "tag.gpgsign",
    "GIT_CONFIG_VALUE_1": "false",
    "GIT_AUTHOR_NAME": "Test",
    "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "Test",
    "GIT_COMMITTER_EMAIL": "test@example.com",
}


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=repo, env=GIT_ENV, capture_output=True, text=True, check=True)
    return result.stdout.strip()


def commit_file(repo: Path, rel: str, text: str = "x\n", message: str = "change") -> str:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    git(repo, "add", rel)
    git(repo, "commit", "-m", message)
    return git(repo, "rev-parse", "HEAD")


def write_summary(plugin: Path, name: str, model: str, started_at: str, commit: str = "abc", files: dict | None = None) -> Path:
    path = plugin / "evals/history" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "commit": commit, "started_at": started_at, "model": model, "judge_model": "judge-1",
        "cases": {"case-a": {"score_with": 0.9, "score_without": 0.5, "delta": 0.4}},
    }  # fmt: skip
    if files is not None:
        data["plugin_files"] = files
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def write_skill(plugin: Path, skill: str, model: str | None) -> None:
    path = plugin / f"skills/{skill}/SKILL.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    pin = f"model: {model}\n" if model else ""
    path.write_text(f"---\nname: {skill}\ndescription: d\n{pin}---\n\n# Body\nmodel: not-frontmatter\n", encoding="utf-8")


class EvalPairingTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = Path(self._tmp.name)
        self.plugin = self.repo / "plugins/demo"
        git(self.repo, "init", "-q", "-b", "main")

    def test_pinned_model_reads_frontmatter_only(self):
        write_skill(self.plugin, "one", "model-a")
        self.assertEqual(RELEASE.pinned_model(self.plugin), "model-a")

    def test_pinned_model_strips_quotes(self):
        path = self.plugin / "skills/one/SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_text('---\nname: one\nmodel: "model-a"\n---\n', encoding="utf-8")
        self.assertEqual(RELEASE.pinned_model(self.plugin), "model-a")

    def test_pinned_model_refuses_none_and_two(self):
        write_skill(self.plugin, "one", None)
        with self.assertRaises(RELEASE.ReleaseError):
            RELEASE.pinned_model(self.plugin)
        write_skill(self.plugin, "one", "model-a")
        write_skill(self.plugin, "two", "model-b")
        with self.assertRaisesRegex(RELEASE.ReleaseError, "more than one"):
            RELEASE.pinned_model(self.plugin)

    def test_two_skills_with_the_same_pin_agree(self):
        write_skill(self.plugin, "one", "model-a")
        write_skill(self.plugin, "two", "model-a")
        self.assertEqual(RELEASE.pinned_model(self.plugin), "model-a")

    def test_newest_summary_for_pinned_model_wins(self):
        write_summary(self.plugin, "old_a.json", "model-a", "2026-01-01T00:00:00.000Z")
        newest = write_summary(self.plugin, "new_a.json", "model-a", "2026-02-01T00:00:00.000Z")
        write_summary(self.plugin, "newer_b.json", "model-b", "2026-03-01T00:00:00.000Z")
        self.assertEqual(RELEASE.paired_summary(self.plugin, "model-a"), newest)

    def test_no_summary_for_model_refuses(self):
        write_summary(self.plugin, "b.json", "model-b", "2026-03-01T00:00:00.000Z")
        with self.assertRaises(RELEASE.ReleaseError):
            RELEASE.paired_summary(self.plugin, "model-a")

    def summary_at(self, commit: str, files: dict | None = None) -> Path:
        return write_summary(self.plugin, "s.json", "model-a", "2026-01-01T00:00:00.000Z", commit=commit, files=files)

    def test_coverage_lists_plugin_file_changes_only(self):
        scored = commit_file(self.repo, "plugins/demo/skills/s/SKILL.md", message="scored")
        commit_file(self.repo, "plugins/demo/skills/s/rules.md", message="behavior change")
        commit_file(self.repo, "plugins/demo/changelog.d/1.feature.md", message="fragment")
        commit_file(self.repo, "plugins/demo/CHANGELOG.md", message="changelog")
        commit_file(self.repo, "plugins/demo/evals/history/s.json", message="summary")
        commit_file(self.repo, "plugins/other/file.md", message="other plugin")
        self.assertEqual(RELEASE.uncovered_files(self.plugin, self.summary_at(scored)), [("added", "skills/s/rules.md")])

    def test_reports_changed_added_and_removed(self):
        commit_file(self.repo, "plugins/demo/keep.md", "1\n")
        commit_file(self.repo, "plugins/demo/gone.md", "1\n")
        scored = commit_file(self.repo, "plugins/demo/edit.md", "1\n")
        commit_file(self.repo, "plugins/demo/edit.md", "2\n")
        commit_file(self.repo, "plugins/demo/new.md", "1\n")
        git(self.repo, "rm", "-q", "plugins/demo/gone.md")
        git(self.repo, "commit", "-q", "-m", "remove")
        self.assertEqual(
            RELEASE.uncovered_files(self.plugin, self.summary_at(scored)),
            [("changed", "edit.md"), ("removed", "gone.md"), ("added", "new.md")],
        )

    def test_non_hash_scored_commit_is_refused(self):
        for files in (None, {}):
            with self.subTest(files=files), self.assertRaisesRegex(RELEASE.ReleaseError, "not a commit hash"):
                RELEASE.uncovered_files(self.plugin, self.summary_at("--output=/tmp/x", files))

    def test_coverage_is_empty_when_nothing_changed(self):
        scored = commit_file(self.repo, "plugins/demo/a.md", message="scored")
        self.assertEqual(RELEASE.uncovered_files(self.plugin, self.summary_at(scored)), [])

    def test_squash_merge_uses_the_kept_branch_tip(self):
        commit_file(self.repo, "plugins/demo/a.md", message="base")
        git(self.repo, "checkout", "-q", "-b", "work")
        scored = commit_file(self.repo, "plugins/demo/skills/s/rules.md", message="scored")
        git(self.repo, "checkout", "-q", "main")
        git(self.repo, "merge", "--squash", "work")
        git(self.repo, "commit", "-q", "-m", "squash")
        summary = self.summary_at(scored)
        self.assertEqual(RELEASE.uncovered_files(self.plugin, summary), [])
        commit_file(self.repo, "plugins/demo/skills/s/rules.md", "later\n", "later change")
        self.assertEqual(RELEASE.uncovered_files(self.plugin, summary), [("changed", "skills/s/rules.md")])

    def test_recorded_map_covers_an_absent_commit(self):
        commit_file(self.repo, "plugins/demo/a.md", "1\n")
        head = RELEASE.plugin_files(self.repo, "plugins/demo", "HEAD")
        self.assertEqual(RELEASE.uncovered_files(self.plugin, self.summary_at("0" * 40, head)), [])
        stale = {**head, "a.md": "0" * 40}
        self.assertEqual(RELEASE.uncovered_files(self.plugin, self.summary_at("0" * 40, stale)), [("changed", "a.md")])

    def test_malformed_map_is_refused(self):
        commit_file(self.repo, "plugins/demo/a.md")
        summary = self.summary_at("a" * 40)
        data = json.loads(summary.read_text(encoding="utf-8"))
        data["plugin_files"] = []
        summary.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(RELEASE.ReleaseError, "not a map"):
            RELEASE.uncovered_files(self.plugin, summary)

    def test_unknown_when_no_map_and_commit_absent(self):
        commit_file(self.repo, "plugins/demo/a.md")
        self.assertIsNone(RELEASE.uncovered_files(self.plugin, self.summary_at("0" * 40)))

    def test_exclusions_and_map_match_the_recorder(self):
        recorder = load_recorder()
        self.assertEqual(RELEASE.EXCLUDED, recorder.EXCLUDED)
        for rel in ("skills/s/SKILL.md", "evals/case/case.yaml", "changelog.d/1.misc.md", "CHANGELOG.md", "evals/history/s.json"):
            commit_file(self.repo, f"plugins/demo/{rel}", f"{rel}\n")
        commit_file(self.repo, "plugins/other/file.md")
        expected = {"skills/s/SKILL.md", "evals/case/case.yaml"}
        self.assertEqual(set(RELEASE.plugin_files(self.repo, "plugins/demo", "HEAD")), expected)
        self.assertEqual(RELEASE.plugin_files(self.repo, "plugins/demo", "HEAD"), recorder.plugin_files(self.plugin))

    def test_eval_block_renders_table_and_coverage(self):
        summary = write_summary(self.plugin, "s.json", "model-a", "2026-01-01T00:00:00.000Z", commit="a" * 40)
        covered = RELEASE.eval_block(self.plugin, summary, [])
        self.assertIn("`s.json`", covered)
        self.assertIn("`model-a`", covered)
        self.assertIn("`judge-1`", covered)
        self.assertIn("`" + "a" * 12 + "`", covered)
        self.assertIn("| case-a | 0.90 | 0.50 | +0.40 |", covered)
        self.assertIn("The summary covers this release.", covered)
        listed = RELEASE.eval_block(self.plugin, summary, [("changed", "skills/s/rules.md"), ("added", "new.md")])
        self.assertIn("Plugin files that differ from the scored state:", listed)
        self.assertIn("- changed `skills/s/rules.md`", listed)
        self.assertIn("- added `new.md`", listed)
        self.assertNotIn("covers this release", listed)
        unknown = RELEASE.eval_block(self.plugin, summary, None)
        self.assertIn("Coverage unknown: this summary predates content fingerprints and its scored commit is not in this clone.", unknown)
        self.assertNotIn("covers this release", unknown)


def towncrier_command() -> str:
    """The TOWNCRIER value the Makefile defines, so the tests run the pinned command."""
    result = subprocess.run(
        ["make", "-s", "-f", "Makefile", "-f", "-", "print-towncrier"],
        input="print-towncrier: ; @echo $(TOWNCRIER)\n",
        cwd=ROOT, capture_output=True, text=True, check=True,
    )  # fmt: skip
    return result.stdout.strip()


class ReleaseFixture(unittest.TestCase):
    """A two-plugin repository with a scored eval summary, a behavior commit, and a news fragment."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = Path(self._tmp.name)
        git(self.repo, "init", "-q", "-b", "main")
        shutil.copy(ROOT / "towncrier.toml", self.repo / "towncrier.toml")
        (self.repo / "scripts").mkdir()
        shutil.copy(ROOT / "scripts/changelog-template.md", self.repo / "scripts/changelog-template.md")
        make_marketplace(self.repo, {"alpha": ("1.0.0", "1.0.0"), "beta": ("2.0.0", "2.0.0")})
        for name in ("alpha", "beta"):
            plugin = self.repo / "plugins" / name
            write_skill(plugin, name, "model-a")
            (plugin / "changelog.d").mkdir()
            (plugin / "changelog.d/.gitkeep").write_text("", encoding="utf-8")
            (plugin / "CHANGELOG.md").write_text("# Changelog\n\n<!-- towncrier release notes start -->\n", encoding="utf-8")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "initial")
        self.scored = git(self.repo, "rev-parse", "HEAD")
        write_summary(self.repo / "plugins/alpha", "s.json", "model-a", "2026-01-01T00:00:00.000Z", commit=self.scored)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "record summary")
        commit_file(self.repo, "plugins/alpha/skills/alpha/rules.md", message="behavior change")
        self.fragment = "plugins/alpha/changelog.d/12.feature.md"
        commit_file(self.repo, self.fragment, "Adds a release target for volunteers.\n", "add fragment")

    def release(self, version="1.1.0", plugin="alpha", **env):
        full = {
            **GIT_ENV,
            "TOWNCRIER": towncrier_command(),
            "RELEASE_CHECK_CMD": "true",
            "RELEASE_TAG_CMD": f"git tag -a {plugin}--v{version} -m {plugin}-{version}",
            **env,
        }
        full = {key: value for key, value in full.items() if value is not None}
        args = [sys.executable, str(ROOT / "scripts/release.py"), "--root", str(self.repo)]
        if plugin is not None:
            args += ["--plugin", plugin]
        if version is not None:
            args += ["--version", version]
        return subprocess.run(args, env=full, capture_output=True, text=True, check=False)

    def status(self) -> str:
        return git(self.repo, "status", "--porcelain")

    def assert_refused(self, result, message: str) -> None:
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(message, result.stderr)
        self.assertEqual(self.status(), "")


class RefusalTest(ReleaseFixture):
    def test_missing_arguments(self):
        self.assert_refused(self.release(plugin=""), "PLUGIN and VERSION")
        self.assert_refused(self.release(version=""), "PLUGIN and VERSION")

    def test_unknown_plugin(self):
        self.assert_refused(self.release(plugin="nope"), "not in the marketplace")

    def test_towncrier_unset(self):
        self.assert_refused(self.release(TOWNCRIER=""), "TOWNCRIER is not set")

    def test_invalid_and_non_increasing_versions(self):
        self.assert_refused(self.release(version="v1.1.0"), "not a valid SemVer")
        self.assert_refused(self.release(version="1.0.0"), "higher precedence")
        self.assert_refused(self.release(version="0.9.0"), "higher precedence")

    def test_dirty_tree_including_untracked(self):
        (self.repo / "stray.txt").write_text("x", encoding="utf-8")
        result = self.release()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not clean", result.stderr)
        self.assertEqual(self.status(), "?? stray.txt")

    def test_existing_tag(self):
        git(self.repo, "tag", "alpha--v1.1.0")
        self.assert_refused(self.release(), "already exists")

    def test_misnamed_fragments(self):
        for name in ("12.feat.md", "12.feature.txt", "1.eval.md", "notes.md"):
            with self.subTest(name=name):
                commit_file(self.repo, f"plugins/alpha/changelog.d/{name}", "x\n", f"add {name}")
                self.assert_refused(self.release(), name)
                git(self.repo, "rm", "-q", f"plugins/alpha/changelog.d/{name}")
                git(self.repo, "commit", "-q", "-m", f"remove {name}")

    def test_no_fragment(self):
        git(self.repo, "rm", "-q", self.fragment)
        git(self.repo, "commit", "-q", "-m", "drop fragment")
        self.assert_refused(self.release(), "no news fragment")

    def test_no_paired_summary(self):
        git(self.repo, "rm", "-q", "plugins/alpha/evals/history/s.json")
        git(self.repo, "commit", "-q", "-m", "drop summary")
        self.assert_refused(self.release(), "no summary for the pinned model")

    def test_failing_check_stops_before_any_write(self):
        result = self.release(RELEASE_CHECK_CMD="false")
        self.assert_refused(result, "the check failed")
        self.assertIn("using override: false", result.stdout)


@unittest.skipUnless(shutil.which("uvx"), "uvx is not installed")
class EndToEndReleaseTest(ReleaseFixture):
    def test_release_commits_and_tags(self):
        before = git(self.repo, "rev-parse", "HEAD")
        result = self.release()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual(git(self.repo, "rev-list", "--count", f"{before}..HEAD"), "1")
        self.assertEqual(self.status(), "")
        changed = set(git(self.repo, "diff", "--name-only", "HEAD~1").splitlines())
        self.assertEqual(
            changed,
            {
                "plugins/alpha/.claude-plugin/plugin.json",
                ".claude-plugin/marketplace.json",
                "plugins/alpha/CHANGELOG.md",
                self.fragment,
            },
        )
        diff = git(self.repo, "diff", "-U0", "HEAD~1", "--", ".claude-plugin/marketplace.json").splitlines()
        edits = [line for line in diff if line[:1] in "+-" and line[:3] not in ("+++", "---")]
        self.assertEqual(edits, ['-      "version": "1.0.0"', '+      "version": "1.1.0"'])
        beta = json.loads((self.repo / "plugins/beta/.claude-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(beta["version"], "2.0.0")
        market = json.loads((self.repo / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(market["version"], "0.1.0")
        self.assertEqual([p["version"] for p in market["plugins"]], ["1.1.0", "2.0.0"])
        alpha = json.loads((self.repo / "plugins/alpha/.claude-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(alpha["version"], "1.1.0")

        changelog = (self.repo / "plugins/alpha/CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("## 1.1.0 (", changelog)
        self.assertIn("Adds a release target for volunteers.", changelog)
        self.assertIn("Summary file: `s.json`", changelog)
        self.assertIn("| case | with skill | without skill | delta |\n|---|---|---|---|\n| case-a | 0.90 | 0.50 | +0.40 |", changelog)
        self.assertIn("- added `skills/alpha/rules.md`", changelog)
        self.assertNotIn("covers this release", changelog)
        self.assertNotIn("add fragment", changelog)
        self.assertEqual([p.name for p in (self.repo / "plugins/alpha/changelog.d").iterdir()], [".gitkeep"])
        self.assertEqual(git(self.repo, "cat-file", "-t", "alpha--v1.1.0"), "tag")
        self.assertEqual(git(self.repo, "rev-parse", "alpha--v1.1.0^{commit}"), git(self.repo, "rev-parse", "HEAD"))

    def test_failing_tag_leaves_the_commit_and_prints_the_rerun_command(self):
        result = self.release(RELEASE_TAG_CMD="false")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("release commit is complete", result.stderr)
        self.assertIn("false", result.stderr)
        self.assertEqual(git(self.repo, "log", "-1", "--format=%s"), "chore: release alpha 1.1.0")
        self.assertEqual(git(self.repo, "tag", "--list"), "")
        self.assertIn("using override: false", result.stdout)


    def test_missing_tag_executable_prints_the_rerun_command(self):
        result = self.release(RELEASE_TAG_CMD="/nonexistent/tagger alpha")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("release commit is complete", result.stderr)
        self.assertIn("/nonexistent/tagger alpha", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


class SquashMergeCoverageTest(ReleaseFixture):
    """A summary scored on a branch that was squash-merged, as this repository merges pull requests."""

    def squash_merge(self, scored_commit_summary: str | None = None) -> str:
        git(self.repo, "checkout", "-q", "-b", "work")
        scored = commit_file(self.repo, "plugins/alpha/skills/alpha/rules.md", "scored\n", "scored work")
        write_summary(self.repo / "plugins/alpha", "branch.json", "model-a", "2026-02-01T00:00:00.000Z", commit=scored_commit_summary or scored)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "record branch summary")
        git(self.repo, "checkout", "-q", "main")
        git(self.repo, "merge", "--squash", "work")
        git(self.repo, "commit", "-q", "-m", "squash work")
        return scored

    def refuse_check(self) -> str:
        with unittest.mock.patch.dict(os.environ, {"TOWNCRIER": "true"}):
            block, _ = RELEASE.refuse_unless_ready(self.repo, "alpha", "1.1.0")
        return block

    def test_squash_merged_summary_covers_the_release(self):
        self.squash_merge()
        self.assertIn("The summary covers this release.", self.refuse_check())

    def test_missing_scored_object_does_not_refuse(self):
        self.squash_merge(scored_commit_summary="0" * 40)
        self.assertIn("Coverage unknown", self.refuse_check())


class NoPushTest(unittest.TestCase):
    def test_script_never_pushes(self):
        source = (ROOT / "scripts/release.py").read_text(encoding="utf-8")
        self.assertNotIn('"push"', source)
        self.assertNotIn("git push", source)
        self.assertNotIn("--push", source)


if __name__ == "__main__":
    unittest.main()
