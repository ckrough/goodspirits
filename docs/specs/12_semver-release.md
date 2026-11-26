---
title: Add a semver release target with towncrier changelogs
issue: 12
date: 2026-11-26
---

# Add a semver release target with towncrier changelogs

## Requirements

1. `make release PLUGIN=<name> VERSION=X.Y.Z` releases one plugin named in `.claude-plugin/marketplace.json`, and refuses a missing or unknown `PLUGIN` and a missing `VERSION`.
2. The release refuses a `VERSION` that does not match the SemVer 2.0.0 grammar (no `v` prefix, no leading zeroes), and one whose precedence under SemVer rule 11 is not higher than the plugin's current version.
3. The release refuses, before changing any file, when the working tree is dirty, when tag `<name>--vX.Y.Z` exists, when the plugin's `changelog.d/` holds no news fragment, or when the plugin's `evals/history/` holds no summary for the writer model its skill pins.
4. The release runs `make check` after those refusals and before changing any file, and stops when it fails.
5. The release sets `version` in `plugins/<name>/.claude-plugin/plugin.json` and in the plugin's entry in `.claude-plugin/marketplace.json`, and leaves the top-level marketplace `version` and every other plugin untouched.
6. The release runs towncrier to fold the plugin's fragments into `plugins/<name>/CHANGELOG.md` under a `X.Y.Z` heading, and removes the consumed fragments.
7. The changelog entry for the release names the paired summary file, its writer and judge models, its scored commit, and each case's with-skill score, without-skill score, and difference, with no set-wide average.
8. The changelog entry lists, by short hash and subject, every commit after the summary's scored commit that changes a path under `plugins/<name>/` other than `evals/history/`, `changelog.d/`, and `CHANGELOG.md`; with none, it says the summary covers the release.
9. The paired summary is the newest file in `plugins/<name>/evals/history/` whose `model` equals the `model:` the plugin's skill pins in its `SKILL.md` frontmatter.
10. The release makes exactly one commit, holding the two version edits, `CHANGELOG.md`, and the fragment deletions, and then creates the annotated tag `<name>--vX.Y.Z` at that commit with `claude plugin tag`. It never pushes.
11. `make check` fails when any plugin's `plugin.json` version differs from its marketplace entry's version, or when either is not valid SemVer 2.0.0.
12. towncrier runs as `uvx towncrier@26.9.0` with `--exclude-newer`, pinned in one Makefile variable, configured by a committed `towncrier.toml` at the repository root, with towncrier's default fragment types and no `pyproject.toml`.
13. Unit tests for SemVer parsing, rule-11 precedence, the version-agreement check, the summary selection, and the coverage computation run in `make test`.
14. REVIEW.md's Project specifics say that a diff changing a plugin's behavior without a news fragment in that plugin's `changelog.d/` is an Important finding.
15. The `CLAUDE.md` Commands table and the README document `make release`, how to write a news fragment, the tag name, and how a release pairs with its eval score.

## Design

**Script.** `scripts/release.py`, standard library only, holds the logic; `make release` runs `python3 scripts/release.py --plugin $(PLUGIN) --version $(VERSION)`. `scripts` joins `plugins tests` in the `lint` and `format` targets. Its functions:

- `parse_semver(text) -> Version` matches the official SemVer 2.0.0 regex and returns the core numbers, the pre-release identifiers, and the build metadata; `precedes(a, b)` applies rule 11 (numeric fields as numbers, a pre-release below its release, pre-release identifiers compared one by one, numeric below alphanumeric, build metadata ignored).
- `plugin_versions(root) -> list[(name, plugin_json_version, entry_version)]` reads `marketplace.json` and each entry's `source` `plugin.json`. `tests/test_release.py` asserts every pair agrees and parses, which is requirement 11; CI runs it through `make check` and needs no `claude` CLI.
- `pinned_model(plugin_dir)` reads `model:` from the plugin's `skills/*/SKILL.md` frontmatter, as the Makefile's `SKILL_MODEL` does today.
- `paired_summary(plugin_dir, model) -> Path` picks the newest `evals/history/*.json` by its `started_at` whose `model` matches.
- `uncovered_commits(plugin_dir, scored_commit) -> list[(hash, subject)]` runs `git log --format=%h %s <scored>..HEAD -- plugins/<name> ':!plugins/<name>/evals/history' ':!plugins/<name>/changelog.d' ':!plugins/<name>/CHANGELOG.md'`. It excludes the fragment and changelog paths too, because a fragment-only commit and an earlier release's changelog change no behavior. The version bump of an earlier release commit still counts; see Flagged concerns.

**Release sequence.** `main` runs, in order:

1. Refusals, no file touched: arguments, `parse_semver`, `precedes(current, new)`, `git status --porcelain` empty, `git tag --list <name>--v<new>` empty, at least one fragment, a paired summary.
2. `make check`.
3. Write the two `version` fields, preserving each JSON file's two-space indent and trailing newline.
4. Write a generated fragment `plugins/<name>/changelog.d/+eval.eval.md` holding the eval block of requirements 7 and 8, as a Markdown table of cases.
5. `uvx --exclude-newer <date> towncrier@26.9.0 build --config towncrier.toml --dir plugins/<name> --name <name> --version <new> --yes`. towncrier writes `CHANGELOG.md` and `git rm`s every fragment it consumed, the generated one included.
6. `git add` the two manifests and `CHANGELOG.md`; `git commit -m "chore: release <name> <new>"`.
7. `claude plugin tag plugins/<name> -m "<name> %s"`, which checks the tree is clean, the tag is new, and `plugin.json` agrees with its entry, then tags HEAD.

A failure after step 3 stops with the edited files left in place and prints `git restore --staged --worktree .` (and `git clean` for the generated fragment) as the way back; the script never resets on its own. The commit and the tag are signed with the maintainer's SSH key, so the target runs outside the Claude sandbox, as `! make release ...`.

**towncrier configuration.** `towncrier.toml` at the root sets `directory = "changelog.d"`, `filename = "CHANGELOG.md"`, `start_string`, Markdown output, `title_format = "## {version} ({project_date})"`, and the five default types (`feature`, `bugfix`, `doc`, `removal`, `misc`) plus one internal type `eval`, named "Eval score", with `showcontent = true`, that only `release.py` writes. `--dir plugins/<name>` resolves `directory` and `filename` against the plugin, so one config serves every plugin. Each plugin's `CHANGELOG.md` starts as a stub holding the `start_string` marker. `changelog.d/` carries a `.gitkeep`. The `--exclude-newer` date lives beside the version in the Makefile variable `TOWNCRIER`.

**Fragments.** A contributor adds `plugins/<name>/changelog.d/<issue>.<type>.md`, or `+<slug>.<type>.md` with no issue, holding one or two sentences for a volunteer reading the changelog. `changelog.d/` and `CHANGELOG.md` sit in the plugin folder and ship with installs, which is harmless.

**Tests.** `tests/test_release.py` covers requirement 13 with fixture trees in a temporary git repository: SemVer accept and reject tables from the spec's examples, a precedence table from rule 11's example chain, a mismatched-version marketplace, summary selection among several models, and coverage with a behavior commit, a fragment-only commit, and an `evals/history/` commit after the scored one. One test runs the agreement check against the real repository.

## Decisions applied

- ADR 0001: each plugin is released on its own under SemVer 2.0.0, with towncrier fragments in `plugins/<name>/changelog.d/` folded into `plugins/<name>/CHANGELOG.md`, a local annotated `<name>--vX.Y.Z` tag from `claude plugin tag` that is never pushed, plugin and entry versions checked in `make check`, and the top-level marketplace version tied to no plugin.

## Flagged concerns

- Resolved by the operator: the internal `eval` fragment type, written only by `release.py`, is accepted beside the five default types contributors use, because the default `misc` type hides its content.
- Resolved by the operator: coverage also excludes `changelog.d/` and `CHANGELOG.md`, so a fragment-only commit does not mark a release unscored.
- Resolved by the operator: an earlier release commit after the scored commit is listed as uncovered, since its version change is a real change; no version-only filter.
- Resolved by the operator: a plugin with no eval suite cannot be released; every plugin has one today, and a future plugin without evals reopens this.
- Open for the plan: confirm that towncrier's `--dir` resolves `directory` and `filename` against the plugin folder, that an `eval` type with `showcontent = true` renders a Markdown table intact, and the `--exclude-newer` date that resolves `towncrier@26.9.0` and its dependencies.

## Acceptance tests

- Requirement 1: `make release` with no `PLUGIN`, with `PLUGIN=nope`, and with no `VERSION` each exit nonzero with a message naming the problem; unit tests cover the argument checks.
- Requirement 2: unit tests reject `v1.2.3`, `01.2.3`, `1.2`, `1.2.3-`, and accept `1.0.0-alpha.1+build.5`; `precedes` orders `1.0.0-alpha < 1.0.0-alpha.1 < 1.0.0-alpha.beta < 1.0.0-beta < 1.0.0-beta.2 < 1.0.0-beta.11 < 1.0.0-rc.1 < 1.0.0`; a release of `0.5.0` or `0.4.9` over `0.5.0` is refused.
- Requirement 3: in a fixture repository, a dirty tree, an existing tag, an empty `changelog.d/`, and no matching summary each refuse, and `git status --porcelain` is unchanged afterward.
- Requirement 4: a fixture whose `make check` fails stops before step 3, with no file changed.
- Requirement 5: after a fixture release, `plugin.json` and the entry hold the new version and `git diff HEAD~1 -- .claude-plugin/marketplace.json` shows only the entry's `version` line.
- Requirement 6: after a fixture release, `CHANGELOG.md` holds `## X.Y.Z` with each fragment's text and `changelog.d/` holds only `.gitkeep`.
- Requirements 7 and 8: the fixture release's changelog entry names the summary file, both models, the scored commit, a row per case, and exactly the behavior commit as uncovered.
- Requirement 9: a unit test picks the newest summary for the pinned model over a newer summary for another model.
- Requirement 10: after a fixture release, `git log -1 --stat` shows the four kinds of change, `git cat-file -t <name>--vX.Y.Z` prints `tag`, the tag points at HEAD, and `git ls-remote --tags` is unchanged. The first real release is run by the maintainer and read.
- Requirement 11: `tests/test_release.py` fails on a fixture marketplace whose versions differ and passes on the real repository; `make check` runs it.
- Requirement 12: `make -n release PLUGIN=x VERSION=1.0.0` and reading the Makefile show the single `TOWNCRIER` variable; `towncrier.toml` exists; `git ls-files pyproject.toml` is empty.
- Requirement 13: `make test` runs `tests/test_release.py`.
- Requirement 14: reading REVIEW.md's Project specifics.
- Requirement 15: reading the `CLAUDE.md` Commands table and the README release section.
