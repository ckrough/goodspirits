---
title: Judge eval coverage by plugin contents, not commit ancestry
issue: 21
type: Bug
date: 2026-11-29
---

# Judge eval coverage by plugin contents, not commit ancestry

## Context

`make release` decides which plugin changes an eval summary does not cover with `uncovered_commits` in `scripts/release.py`, which runs `git log <scored>..HEAD`. That is correct only when the scored commit is an ancestor of `HEAD`. This repository squash-merges pull requests, so a summary scored on an issue branch names a commit that never reaches `main`.

The reproduction, from the issue: change the plugin on an issue branch, run `make eval` and `make eval-record`, commit the summary, squash-merge, then run `make release` in a fresh clone of `main`. The release refuses with a git error (exit 128) on the missing scored commit. In the original clone it instead lists the squash commit and earlier commits as not covered: the 0.5.1 release paired `4274baf` and listed `2ad8562` (#17, the squash of the scored work) and `55eb0e6` (#15). `4274baf` is on no remote branch, so every fresh clone refuses today.

The operator chose the fix, recorded in ADR 0002, which supersedes ADR 0001:

- Each summary records `plugin_files`, a map from every tracked plugin file's path to its git blob hash, leaving out `evals/history/`, `evals/results/`, `changelog.d/`, and `CHANGELOG.md`. The release builds the same map at `HEAD` and, where they differ, lists each file added, removed, or changed since scoring, in place of the commit list.
- A summary without `plugin_files` falls back to the map at its scored commit when that commit's object is in the clone. When it is not, the changelog block says coverage is unknown and the release goes ahead.

Out of scope: adding `plugin_files` to summaries already committed under `evals/history/`, and a news fragment, since this changes maintainer tooling rather than anything the plugin's users see.

## Files

- `docs/plans/21_eval-coverage-by-contents.md`
- `docs/decisions/0002_eval-coverage-by-contents.md`
- `docs/decisions/0001_plugin-release-process.md`
- `tests/test_release.py`
- `tests/test_record_eval.py`
- `scripts/release.py`
- `plugins/adoption-profile-writing/evals/record_eval.py`
- `README.md`
- `CLAUDE.md`

## Work order

0. Commit this plan, `docs/decisions/0002_eval-coverage-by-contents.md`, and the supersession edit to `docs/decisions/0001_plugin-release-process.md` together, once the operator approves the plan.
1. Commit failing tests in `tests/test_release.py` that reproduce the bug through code that exists today. Add a `ReleaseFixture`-style squash-merge scenario: the scored commit and its summary are made on a branch, the branch is squash-merged onto `main` with `git merge --squash` and a commit, and the branch is kept so the object stays. It calls `RELEASE.refuse_unless_ready` and asserts the block contains "The summary covers this release." It fails today because the squash commit is listed. Add a missing-object variant whose summary names `"0" * 40` and asserts `refuse_unless_ready` raises no `ReleaseError`; today it raises "not in this clone's history". `make test` fails on these two tests only; commit them alone.
2. `scripts/release.py`:
   - Add `EXCLUDED = ("evals/history/", "evals/results/", "changelog.d/", "CHANGELOG.md")`.
   - Add `plugin_files(repo, rel, rev)` from `git ls-tree -r -z <rev> -- <rel>`, with keys relative to the plugin directory and excluded paths dropped.
   - Add `uncovered_files(plugin_dir: Path, summary: Path, repo: Path | None = None) -> list[tuple[str, str]] | None`, with `repo` defaulting to `plugin_dir.parent.parent` as today. It refuses a `commit` that is not a 7-to-40-character hex hash before any git call, even when `plugin_files` is present. It checks object presence with `git cat-file -e <commit>^{commit}`, and returns sorted `(change, path)` pairs with change `added`, `removed`, or `changed`, or `None` when coverage is unknown.
   - Remove `uncovered_commits`. `eval_block` renders `None` as "Coverage unknown: this summary predates content fingerprints and its scored commit is not in this clone.", `[]` as "The summary covers this release.", and otherwise "Plugin files that differ from the scored state:" followed by one `` - changed `path` `` line per file. `refuse_unless_ready` calls `uncovered_files`.
   - Replace the `uncovered_commits` tests with `uncovered_files` tests (listed under Tests), update `test_eval_block_renders_table_and_coverage`, and change `EndToEndReleaseTest`'s commit-subject assertion (`tests/test_release.py:372`) to assert `` - added `skills/alpha/rules.md` `` and that "covers this release" is absent.
   - `make check` exits 0; commit.
3. `plugins/adoption-profile-writing/evals/record_eval.py`: add a module constant holding the same exclusion tuple, and add `plugin_files` to each summary from `git ls-tree -r -z HEAD` run in the plugin directory, where paths are relative to the working directory. Update the module docstring to say a summary records the plugin's file hashes. Add the tests for this step named under Tests. `make check` exits 0; commit.
4. Docs:
   - `README.md` near line 66: each summary also records the plugin's file hashes.
   - `README.md` near line 94: the changelog lists each plugin file added, removed, or changed since scoring (a release's version bump included), says the summary covers the release, or says coverage is unknown.
   - `CLAUDE.md`: the `make eval-record` row, and the release paragraph's sentence "lists every later commit that changes the plugin".
   - `make check` exits 0; commit.

Steps 3 and 4 touch disjoint files and can run in parallel after step 2.

## Tests

In `tests/test_release.py`:

- The squash-merge release (step 1) reports the summary covers the release.
- The missing-object release (step 1) completes its refusal checks without a `ReleaseError`.
- `uncovered_files` returns `[]` after a squash merge with no later plugin change, using the fallback map at the kept branch tip.
- It returns `[("changed", "skills/s/rules.md")]` for a plugin change after the squash merge, and reports `added` and `removed` files.
- It returns `[]` for a summary whose `plugin_files` matches `HEAD` and whose commit object is absent, and the differing file when the map differs.
- It returns `None` for a summary with no map and an absent commit object.
- It ignores changes under `changelog.d/`, `CHANGELOG.md`, and `evals/history/`, and changes to another plugin (`plugins/other/file.md`).
- It refuses a non-hex `commit`, with and without `plugin_files`.
- `eval_block` renders the covered, unknown, and file-list forms.
- `RELEASE.EXCLUDED` equals the recorder's exclusion constant, and `RELEASE.plugin_files` at `HEAD` equals the map the recorder writes for the same fixture repository.
- `EndToEndReleaseTest` uses the fallback map (its fixture summary has no `plugin_files`), and reports `skills/alpha/rules.md` as added, since the fixture commits it after scoring.

In `tests/test_record_eval.py`: the recorded `plugin_files` equals the blob hashes of the plugin's tracked files, without the excluded paths.

## Verification

- `make check` exits 0.
- In this clone, where `4274baf` is present, calling `uncovered_files` on `plugins/adoption-profile-writing/evals/history/2026-11-25T13-27-21Z_4274baf282de_claude-sonnet-5-5.json` returns exactly: `changed .claude-plugin/plugin.json`, `added README.md`, `changed evals/record_eval.py`, and `changed skills/adoption-profile-writing/references/profile-template.md`. These match `git diff --name-status 4274baf HEAD` on the plugin, excluding those paths, and no commit is listed.
- After steps 2 and 3 are committed: `git clone --no-local --single-branch -b issue/21 . "$TMPDIR/gs21"`, then `git -C "$TMPDIR/gs21" cat-file -e 4274baf` exits non-zero, and the same call run against that clone returns `None` with no git error.

## Experiments

No experiment warranted: `git ls-tree`'s working-directory-relative paths and `git cat-file -e` exit codes are documented git behavior, and the step 1 and step 2 tests exercise both.

## Architect review

- Important: `EndToEndReleaseTest` would not report covered, since its fixture adds `skills/alpha/rules.md` after scoring, and line 372 asserts a commit subject -> amended: step 2 changes that assertion and Tests describes the fallback result.
- Important: the 4274baf verification hedged on its expected result -> amended: the exact four-file list, checked against `git diff --name-status`, and the exact fresh-clone commands.
- Important: no step committed ADR 0002, the 0001 edit, or the plan, and the plan path was missing from Files -> amended: step 0 and the Files entry; the draft question removed from step 1.
- Important: the step 1 tests failed only with AttributeError, which proves nothing about the reported bug -> amended: step 1 reproduces through `refuse_unless_ready` with a squash-merge and a missing-object scenario.
- Nit: version bumps and eval-tooling edits show as changed files -> amended: ADR 0002's Consequences and the step 4 README sentence say so; the map stays whole-file.
- Nit: the other-plugin and non-hex tests had no successor -> amended: both named under Tests, with the hex check asserted when `plugin_files` is present.
- Nit: `uncovered_files`'s `summary` type and `repo` default were unspecified -> amended: `summary: Path`, `repo: Path | None = None`.
- Nit: `record_eval.py`'s docstring lists what a summary records -> amended: step 3 updates it.
