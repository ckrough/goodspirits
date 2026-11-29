---
title: Judge a release's eval coverage by the plugin's file contents, recorded in each eval summary
date: 2026-11-29
status: accepted
---

# Judge a release's eval coverage by the plugin's file contents, recorded in each eval summary

## Context

ADR 0001 set the release process and had each changelog entry list "the plugin commits that summary does not cover". `scripts/release.py` found those commits with `git log <scored>..HEAD`, which is correct only when the scored commit is an ancestor of `HEAD`. This repository squash-merges pull requests, so an eval scored on an issue branch records a commit that never reaches `main` (issue #21). In the clone that ran the eval, the range then lists commits the score does cover: the 0.5.1 entry listed `2ad8562`, the squash of the scored work itself. In a fresh clone the scored commit's object is absent and the release refused. The summary recorded only a commit hash, so nothing in a fresh clone said what the scored plugin contained. This ADR supersedes ADR 0001, restating its decisions with the coverage rule changed.

## Decision

- Each plugin is released on its own with `make release PLUGIN=<name> VERSION=X.Y.Z`, under Semantic Versioning 2.0.0.
- Changes are described as towncrier news fragments in `plugins/<name>/changelog.d/`, folded at release into `plugins/<name>/CHANGELOG.md`. towncrier runs as a pinned `uvx towncrier@<version>` with `--exclude-newer`, configured by one root `towncrier.toml`, and is not a project dependency.
- A release is tagged `<name>--vX.Y.Z`, an annotated tag created locally by Claude Code's `claude plugin tag` and never pushed by the target.
- The plugin's `plugin.json` version and its marketplace entry's version agree, checked in `make check`; the top-level marketplace `version` is not tied to any plugin.
- Each changelog entry names the eval summary the release pairs with and its scores per case. Coverage is judged by contents, not ancestry. Each summary carries `plugin_files`, a map from every tracked plugin file's path to its git blob hash, leaving out `evals/history/`, `evals/results/`, `changelog.d/`, and `CHANGELOG.md`. The release builds the same map at `HEAD`. When the maps match, the entry says the summary covers the release; otherwise it lists each plugin file added, removed, or changed since scoring. A summary without `plugin_files` uses the map at its scored commit when that commit's object is in the clone; when it is not, the entry says coverage is unknown and the release goes ahead.

## Consequences

Coverage no longer depends on merge strategy, branch deletion, or clone depth, so any maintainer can release. The changelog names files, not commits, so a reader who wants the commits behind a changed file runs `git log` on it. The exclusion list lives in two scripts, `record_eval.py` and `release.py`, which a test keeps in agreement. Summaries recorded before this change carry no map and report unknown coverage in a clone that lacks their scored commit, until the next `make eval-record`. A change confined to an excluded path, such as an edit to a committed summary, is never reported as uncovered. Every tracked file outside those paths counts, so a release's own version bump in `.claude-plugin/plugin.json` appears as a changed file on the next release unless an eval is recorded in between, and so do edits to the plugin README, the eval cases, and `record_eval.py` that do not change what the skill writes. The old commit listing reported the same changes.
