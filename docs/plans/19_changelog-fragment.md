---
title: Add a news fragment for the 0.5.1 changelog release
issue: 19
type: Task
date: 2026-11-29
---

# Add a news fragment for the 0.5.1 changelog release

## Context

The plugin has had no user-visible change since 0.5.0, which #17 set. #18 added the release tooling and an empty `CHANGELOG.md`. The operator chose 0.5.1 as the first tagged release. It starts the changelog and runs the `claude plugin tag` step, which has never run. `make release` refuses without a news fragment, so this issue adds one.

The issue's acceptance criteria:

- The fragment `plugins/adoption-profile-writing/changelog.d/+changelog.misc.md` reads "The plugin now keeps a changelog, starting with this release."
- `make check` passes.
- After merge, `make release PLUGIN=adoption-profile-writing VERSION=0.5.1` gets past its refusals. The maintainer runs it outside the sandbox.

## Files

- `plugins/adoption-profile-writing/changelog.d/+changelog.misc.md`

## Work order

1. Add `plugins/adoption-profile-writing/changelog.d/+changelog.misc.md` holding the single line `The plugin now keeps a changelog, starting with this release.` It is an orphan fragment (the `+` prefix), because no single issue covers it, and its name matches the `FRAGMENT` pattern in `scripts/release.py`. `make check` exits 0; commit.

## Tests

No test is added; the fragment is data. `tests/test_release.py` already covers fragment-name matching. Its end-to-end test renders only a numbered fragment and the generated eval fragment, so the plain `+slug` bullet is checked by the towncrier draft build under Verification.

## Verification

- `make check` exits 0.
- `python3 -c "import sys; sys.path.insert(0,'scripts'); import release; print(bool(release.FRAGMENT.match('+changelog.misc.md')))"` prints `True`.
- `uvx --exclude-newer 2026-09-05T00:00:00Z towncrier@26.9.0 build --config towncrier.toml --dir plugins/adoption-profile-writing --version 0.5.1 --draft` writes nothing. It prints a Miscellaneous section holding `- The plugin now keeps a changelog, starting with this release.`, with no trailing `()`.
- After merge, on a clean `main`, the maintainer runs `! make release PLUGIN=adoption-profile-writing VERSION=0.5.1`. It passes the refusals, commits `chore: release adoption-profile-writing 0.5.1`, and creates the tag `adoption-profile-writing--v0.5.1`.
  - The eval block pairs the summary that scored `4274baf`.
  - It lists `2ad8562` (#17) and `55eb0e6` (#15) as not covered. They appear because #17 was squash-merged after its eval was scored, so `4274baf` is not an ancestor of `main`.
  - The plugin changes since scoring are one word in a note in `profile-template.md`, the `plugin.json` description, the plugin README, and `record_eval.py`, none of which changes how drafts are written. The operator accepted the listing for 0.5.1 rather than re-running the eval.
  - The release works on this machine only while `4274baf` remains in the local object store.

## Experiments

No experiment warranted: the fragment name is checked against the committed `FRAGMENT` pattern, and the rendered bullet is checked by the towncrier draft build under Verification.

## Architect review

- Important: Verification predicted #18 as the uncovered commit. #18 touches only excluded paths, and `4274baf` is not an ancestor of `main` after #17's squash merge, so the entry will list `2ad8562` and `55eb0e6` -> amended. Verification names those commits and their cause and records the operator's choice to accept the listing. The coverage check's dependence on ancestry, which breaks after any squash merge and fails in a fresh clone, is raised with the operator as a separate Bug.
- Nit: the claim that #18's end-to-end test renders orphan `misc` fragments was wrong -> amended. A towncrier `--draft` build checks the bullet.
- Nit: the import check imported an unused `re` -> amended.
