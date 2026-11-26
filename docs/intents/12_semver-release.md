---
title: Add a semver release target with towncrier changelogs
issue: 12
date: 2026-11-26
---

# Add a semver release target with towncrier changelogs

## Problem

goodspirits has no release process. The plugin version lives in three places, `plugins/adoption-profile-writing/.claude-plugin/plugin.json` and both `version` fields in `.claude-plugin/marketplace.json` (all `0.5.0` today), and each plan bumps them by hand. No check keeps them in agreement, release commits are not tagged, and there is no changelog. #9 added `make eval-record`, which commits a scored summary of an eval run under `plugins/adoption-profile-writing/evals/history/`, but nothing ties a released version to the score of the skill it shipped. Installed users keep their cached copy until the version string changes, so a change merged without a release never reaches the shelter volunteers who use the plugin. More plugins will join the marketplace, so the process has to work for each plugin on its own.

## Outcome

A maintainer releases one plugin with `make release PLUGIN=<name> VERSION=X.Y.Z`. The target checks the tree and the version, runs `make check`, sets the version in the plugin's `plugin.json` and its marketplace entry, folds the plugin's towncrier news fragments into its `CHANGELOG.md`, and writes into that changelog entry the eval summary the release pairs with, its scores, and any plugin commits the summary does not cover. It produces one release commit and tags it `<plugin>--vX.Y.Z`, locally. `make check` fails whenever a plugin's version disagrees with its marketplace entry.

## Constraints

- A release version is valid SemVer 2.0.0: `X.Y.Z` with no leading zeroes, plus an optional pre-release or build suffix. "Higher than the current version" follows precedence rule 11, not a string or plain tuple compare. The `v` belongs only to the tag name, so `VERSION=v1.2.3` is rejected (https://semver.org/spec/v2.0.0.html).
- A released version never changes: `make release` refuses when tag `<plugin>--vX.Y.Z` already exists and never moves or overwrites a tag (SemVer 2.0.0 rule 3).
- Claude Code does not check versions against SemVer, the `plugin.json` version overrides the marketplace entry's version when both are set, and `claude plugin validate` warns when both are set; the top-level `marketplace.json` `version` is the marketplace's own version. The agreement and SemVer checks are therefore the repository's own code (https://code.claude.com/docs/en/plugins/manifest-reference, https://code.claude.com/docs/en/plugins/marketplace-reference).
- Installed users keep their cached copy until the version string changes, so a plugin change merged without a version bump never reaches them (https://code.claude.com/docs/en/plugins/loading).
- CI runs only `make setup` and `make check`, with a read-only token and no `claude` CLI, so the version-agreement check is a standard-library test inside `make check`, and tagging stays on the maintainer's machine (`.github/workflows/check.yml`, `CLAUDE.md`).
- `make release` never starts an eval. It pairs the release with a summary already committed in the plugin's `evals/history/` and records that summary's writer and judge models, since scores compare only under the same pair (`CLAUDE.md` Commands, `Makefile`).
- towncrier takes the version only from an explicit `--version`, reads a standalone `towncrier.toml` with no `pyproject.toml`, and with `--yes` removes fragments with `git rm`, which stages the deletions; the dirty-tree check runs before the build, and the release commit carries the deletions with the changelog (https://towncrier.readthedocs.io/en/latest/cli.html).
- The repository adds no dependencies and no lockfile (`CLAUDE.md`, `Makefile`).
- Tags are annotated and named `<plugin>--vX.Y.Z`, made by `claude plugin tag`, which also refuses a dirty tree, an existing tag, and a `plugin.json` that disagrees with its marketplace entry (https://code.claude.com/docs/en/plugins/cli-reference, operator requirement: more plugins will join the marketplace).
- towncrier's configuration is a standalone `towncrier.toml`, and the tool is pinned in one Makefile variable as `uvx towncrier@26.9.0`, matching how ruff is pinned (https://towncrier.readthedocs.io/en/stable/configuration.html, https://docs.astral.sh/uv/concepts/tools/).
- The towncrier call adds `--exclude-newer` or pinned `--with` packages, because `uvx tool@version` pins only the tool and not its dependencies (https://docs.astral.sh/uv/concepts/tools/).
- `make release` creates a local tag and never pushes; the maintainer pushes (SemVer 2.0.0 rule 3, `~/.claude/CLAUDE.md` git protocol).
- Each plugin is released on its own, with its own fragments in `plugins/<name>/changelog.d/` and its own `plugins/<name>/CHANGELOG.md` (operator requirement).
- The top-level marketplace `version` is not set by `make release`; it changes only when `marketplace.json` itself changes (operator requirement).
- A summary covers a release when no commit after its scored commit changes anything under the plugin's directory other than `evals/history/` (operator requirement).
- `make release` never prompts. It refuses only when the plugin has no summary for the writer model its skill pins; otherwise it proceeds and lists the uncovered plugin commits in the changelog entry (operator requirement).
- The paired summary is the newest one for the writer model the skill pins, today `claude-sonnet-5-5` (operator requirement).
- The changelog entry shows per-case scores only, with no set-wide average, matching intent #9 (operator requirement, `docs/intents/9_profile-writing-eval.md`).
- A missing news fragment is flagged by a REVIEW.md project rule, not a mechanical check (operator requirement).
- Fragment types are towncrier's defaults: `feature`, `bugfix`, `doc`, `removal`, `misc` (operator requirement).
- The changelog starts at the first release made with `make release`; earlier versions are not backfilled and `0.5.0` is not tagged after the fact (operator requirement).

## Open questions

None.

## Acceptance criteria

- `make release PLUGIN=<name> VERSION=X.Y.Z` sets the version in that plugin's `plugin.json` and its marketplace entry, refusing an unknown plugin, a version that is not valid SemVer 2.0.0, and a version not higher than the current one under precedence rule 11.
- The release creates the annotated tag `<plugin>--vX.Y.Z` through `claude plugin tag` and never pushes it.
- `make check` fails when any `plugin.json` version disagrees with its marketplace entry or is not valid SemVer.
- News fragments live in `plugins/<name>/changelog.d/`; `make release` runs towncrier to fold them into `plugins/<name>/CHANGELOG.md` under the new version and removes the consumed fragments.
- The changelog entry names the eval summary file, its writer and judge models, and each case's with-skill score, without-skill score, and difference, and lists every plugin commit the summary does not cover; the release refuses when the plugin has no summary for the writer model its skill pins.
- `make release` refuses on a dirty working tree before changing any file, and runs `make check`.
- `make release` refuses when the plugin has no news fragments.
- A release produces exactly one commit holding the version bump, the changelog, and the fragment deletions, and the tag points at it.
- towncrier is pinned in one Makefile variable as `uvx towncrier@<version>` with `--exclude-newer`, its configuration is committed in `towncrier.toml`, and no `pyproject.toml` is added.
- Unit tests for SemVer parsing, rule-11 comparison, the version-agreement check, and the coverage computation run in `make check`.
- REVIEW.md carries a project rule that a diff changing plugin behavior without a news fragment is an Important finding.
- The `CLAUDE.md` Commands table and the README document `make release`, news fragments, the tag name, and how a release pairs with its eval score.
