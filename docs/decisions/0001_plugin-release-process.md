---
title: Release each plugin with towncrier changelogs and a per-plugin claude plugin tag
date: 2026-11-26
status: superseded
---

# Release each plugin with towncrier changelogs and a per-plugin claude plugin tag

Superseded by [0002](0002_eval-coverage-by-contents.md).

## Context

goodspirits had no release process: versions were bumped by hand in three places, nothing was tagged, and there was no changelog (issue #12). Installed users keep their cached copy of a plugin until its version string changes, so a release is the only way a change reaches them. The marketplace holds one plugin today and will hold more, so releases, tags, and changelogs have to be per plugin. The repository adds no dependencies and no lockfile, and CI has no `claude` CLI. No earlier ADR exists.

## Decision

- Each plugin is released on its own with `make release PLUGIN=<name> VERSION=X.Y.Z`, under Semantic Versioning 2.0.0.
- Changes are described as towncrier news fragments in `plugins/<name>/changelog.d/`, folded at release into `plugins/<name>/CHANGELOG.md`. towncrier runs as a pinned `uvx towncrier@<version>` with `--exclude-newer`, configured by one root `towncrier.toml`, and is not a project dependency.
- A release is tagged `<name>--vX.Y.Z`, an annotated tag created locally by Claude Code's `claude plugin tag` and never pushed by the target.
- The plugin's `plugin.json` version and its marketplace entry's version agree, checked in `make check`; the top-level marketplace `version` is not tied to any plugin.
- Each changelog entry names the eval summary the release pairs with, its scores per case, and the plugin commits that summary does not cover.

## Consequences

Every behavior change needs a news fragment, enforced in review rather than by a check. Releases depend on towncrier's CLI and on `claude plugin tag`, and run only on a maintainer's machine, outside the Claude sandbox, because the commit and tag are signed. Tags are not the bare `vX.Y.Z` some tooling expects. A plugin without an eval suite cannot be released until the pairing rule changes. Moving off towncrier later means converting fragments and changelogs by hand.
