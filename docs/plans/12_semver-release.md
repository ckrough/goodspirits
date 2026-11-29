---
title: Add a semver release target with towncrier changelogs
issue: 12
type: Feature
date: 2026-11-26
---

# Add a semver release target with towncrier changelogs

## Context

Implements `docs/specs/12_semver-release.md` (requirements 1-15) under ADR 0001. It adds a `make release PLUGIN=<name> VERSION=X.Y.Z` target. The target checks the version against the SemVer 2.0.0 grammar and rule-11 precedence. It refuses on a dirty tree, an existing tag, missing or misnamed fragments, or no eval summary for the writer model the skill pins. Once those checks pass, it runs `make check`, sets the `plugin.json` and marketplace-entry versions, and folds the towncrier fragments plus a generated eval block into `plugins/<name>/CHANGELOG.md`. It then makes one commit and tags it `<name>--vX.Y.Z` with `claude plugin tag`, never pushing. `make check` also gains a version-agreement test.

## Files

- `scripts/release.py`
- `scripts/changelog-template.md`
- `tests/test_release.py`
- `towncrier.toml`
- `plugins/adoption-profile-writing/CHANGELOG.md`
- `plugins/adoption-profile-writing/changelog.d/.gitkeep`
- `Makefile`
- `REVIEW.md`
- `CLAUDE.md`
- `README.md`

## Work order

1. **SemVer and version agreement.**
   - Add `scripts/release.py` with:
     - `parse_semver`, using the official SemVer 2.0.0 regex;
     - `precedes`, implementing rule 11: numeric fields compare as numbers, a pre-release sorts below its release, identifiers compare one by one, numeric below alphanumeric, and build metadata is ignored;
     - `plugin_versions(root)`, which reads `marketplace.json` and each entry's `plugin.json`.
   - Add `tests/test_release.py` with:
     - the accept/reject table: reject `v1.2.3`, `01.2.3`, `1.2`, `1.2.3-`; accept `1.0.0-alpha.1+build.5`;
     - the rule-11 example chain, plus build metadata ignored;
     - a fixture marketplace whose versions disagree, which fails;
     - an agreement test against the real repository (requirement 11).
   - Add `scripts` to the `lint` and `format` targets.
   - `make check` exits 0; commit.
2. **Eval pairing.**
   - `pinned_model(plugin_dir)` reads `model:` from the `skills/*/SKILL.md` frontmatter. It refuses when the skills pin no model, or more than one distinct model.
   - `paired_summary(plugin_dir, model)` returns the newest `evals/history/*.json` by `started_at` whose `model` matches.
   - `uncovered_commits(plugin_dir, scored)` runs `git log --format='%h %s' <scored>..HEAD -- plugins/<name> ':(exclude)plugins/<name>/evals/history' ':(exclude)plugins/<name>/changelog.d' ':(exclude)plugins/<name>/CHANGELOG.md'`. When git exits 128, it reports that the scored commit is not in this clone's history, for example a shallow clone.
   - `eval_block(...)` renders the summary file name, the writer and judge models, the scored commit, and a `case | with | without | delta` table. Below the table it lists the uncovered commits, or says "The summary covers this release."
   - Tests run in fixture git repositories with `-c commit.gpgsign=false`:
     - the newest summary for the pinned model wins over a newer summary for another model;
     - coverage lists a behavior commit and skips commits that touch only fragments, only `CHANGELOG.md`, or only `evals/history`;
     - a missing scored commit gives the clear message;
     - zero pinned models and two distinct pinned models each refuse.
   - `make check` exits 0; commit.
3. **Release target.**
   - **Config.** Add `towncrier.toml` with:
     - `directory = "changelog.d"`, `filename = "CHANGELOG.md"`, and `start_string = "<!-- towncrier release notes start -->\n"`;
     - `title_format = "## {version} ({project_date})"` and `template = "../../scripts/changelog-template.md"`, which resolves against `--dir`;
     - all six types declared, each with `showcontent = true`: `feature`, `bugfix`, `doc`, `removal`, `misc`, and the internal `eval`, named "Eval score". Declaring any type replaces towncrier's defaults, so all six are needed.
   - **Template.** Add `scripts/changelog-template.md`, which renders the `eval` content with no bullet and no continuation indent, so the table stays intact.
   - **Stubs.** Add `plugins/adoption-profile-writing/CHANGELOG.md`, holding only a title and the start marker, and `changelog.d/.gitkeep`.
   - **Commands.** The check, towncrier, and tag commands come from environment variables:
     - `RELEASE_CHECK_CMD`, default `make check`;
     - `TOWNCRIER`, set by the Makefile, with no default; the release refuses when it is unset or empty;
     - `RELEASE_TAG_CMD`, default `claude plugin tag plugins/<name> -m "<name> %s"`.

     Each command is split with `shlex.split` and run without `shell=True`. When `RELEASE_CHECK_CMD` or `RELEASE_TAG_CMD` is set, `release.py` prints `using override: <command>` before running it.
   - **Refusal phase.** Nothing is written during this phase. The release refuses when:
     - `PLUGIN` or `VERSION` is missing or empty;
     - the plugin is not in the marketplace;
     - `TOWNCRIER` is unset or empty;
     - the version is not valid SemVer, or not higher than the current version;
     - `git status --porcelain` is non-empty, untracked files included;
     - `git tag --list <name>--v<new>` is non-empty;
     - `changelog.d/` holds a file other than `.gitkeep` that does not match `^(\d+|\+[\w.-]+)\.(feature|bugfix|doc|removal|misc)(\.\d+)?\.md$` (named in the message);
     - `changelog.d/` holds no matching fragment;
     - the plugin has no paired summary.
   - **Release sequence.** After the refusals pass:
     1. Run the check command.
     2. Write the version in `plugin.json` and in the plugin's own marketplace entry, with a two-space indent and a trailing newline.
     3. Write `changelog.d/+eval.eval.md`.
     4. Run `$TOWNCRIER build --config towncrier.toml --dir plugins/<name> --version <new> --yes`.
     5. `git add` the two manifests, `CHANGELOG.md`, and `changelog.d/`, so the fragment deletions land in the commit even where towncrier removes them without `git rm` (departure, from review).
     6. `git commit -m "chore: release <name> <new>"`.
     7. Run the tag command.
   - **Recovery by phase.** A failure between the first write and the commit prints `git restore --staged --worktree .` (which also brings back the fragments towncrier removed) and `rm -f plugins/<name>/changelog.d/+eval.eval.md`. A failure of the tag command says the release commit is complete and prints the exact tag command to rerun. The script never resets or pushes.
   - **Makefile.** Add `TOWNCRIER := uvx --exclude-newer 2026-09-05T00:00:00Z towncrier@26.9.0`, and `release:` running `TOWNCRIER="$(TOWNCRIER)" python3 scripts/release.py --plugin "$(PLUGIN)" --version "$(VERSION)"`. Add `release` to `.PHONY`.
   - **Fixture.** The fixture repository has two plugins, each with a manifest, marketplace entry, eval summary, and pinned `SKILL.md`. It copies the committed `towncrier.toml` and `scripts/changelog-template.md` at the same depth, so `../../scripts/...` still resolves. Its tests read the `TOWNCRIER` value from the Makefile with `make -s --eval 'print-towncrier: ; @echo $(TOWNCRIER)' print-towncrier`. Child processes get signing turned off through `GIT_CONFIG_COUNT`/`KEY`/`VALUE` (`commit.gpgsign`, `tag.gpgsign` false).
   - **Tests.**
     - Every refusal case, the misnamed `12.feat.md` and `12.feature.txt` and a contributor-written `1.eval.md` included, leaves `git status --porcelain` unchanged.
     - A failing injected check stops before any write.
     - An end-to-end release runs real towncrier, skipped when `shutil.which("uvx")` is None, with a stub tag command `git tag -a <name>--v<new> -m ...`. It asserts:
       - one new commit, holding the two version edits, `CHANGELOG.md`, and the staged fragment deletions;
       - `git diff HEAD~1 -- .claude-plugin/marketplace.json` is exactly one `-`/`+` pair on the released entry's `version` line;
       - the second plugin's `plugin.json` and entry are unchanged, and so is the top-level marketplace version;
       - the CHANGELOG has the `## <new>` heading, each fragment's text, and an intact eval table;
       - `changelog.d/` holds only `.gitkeep`;
       - an annotated tag points at HEAD.
     - A failing injected tag command leaves the commit in place with no tag, and prints the rerun command.
     - The default tag command contains no `--push`, and the source of `release.py` never runs `git push`.
     - An override prints its `using override:` line.
   - `make check` exits 0; commit.
4. **Docs.**
   - `REVIEW.md` Project specifics: a diff that changes a plugin's behavior without a news fragment in that plugin's `changelog.d/` is an Important finding.
   - `CLAUDE.md`:
     - line 5 names the three standard-library scripts, `scripts/release.py` included;
     - the `make lint` and `make format` rows and the healthy `make check` sample read `plugins scripts tests`;
     - a `make release` row joins the Commands table;
     - a paragraph says to run it outside the sandbox as `! make release PLUGIN=... VERSION=...`, because the commit and the tag are signed and `claude plugin tag` needs the network. It also covers fragments, the tag name, eval pairing, coverage, and the recovery messages.
   - `README.md` gets a Releasing section:
     - fragment names, `plugins/<name>/changelog.d/<issue>.<type>.md` or `+<slug>.<type>.md`;
     - the five types;
     - what a release does;
     - the tag name;
     - how a release pairs with its eval score.
   - `make check` exits 0; commit.

## Tests

`tests/test_release.py`:

- SemVer accept and reject cases.
- The rule-11 chain `1.0.0-alpha < 1.0.0-alpha.1 < 1.0.0-alpha.beta < 1.0.0-beta < 1.0.0-beta.2 < 1.0.0-beta.11 < 1.0.0-rc.1 < 1.0.0`, with build metadata ignored.
- Version agreement, on a mismatched fixture and on the real repository.
- Pinned-model detection, summary selection, and coverage.
- The refusal matrix, misnamed fragments included.
- A check failure stops before any write.
- The end-to-end two-plugin release, gated on uvx.
- A tag failure leaves the commit, with no tag, and prints the rerun command.
- No push, and the override notice.

Requirement 10's real tag through `claude plugin tag` is exercised only by the maintainer's first real release.

## Verification

- `make check` exits 0, with `tests/test_release.py` run and its end-to-end test not skipped on the maintainer's machine.
- `make verify` exits 0.
- On the branch with a clean tree, each of the following exits nonzero with a message naming the problem, and `git status --porcelain` stays empty afterward:
  - `make release VERSION=1.0.0`
  - `make release PLUGIN=adoption-profile-writing`
  - `make release PLUGIN=nope VERSION=1.0.0`
  - `make release PLUGIN=adoption-profile-writing VERSION=0.5.0`
- `make -n release PLUGIN=adoption-profile-writing VERSION=0.6.0` shows the `TOWNCRIER` value expanded.

## Experiments

- towncrier per-plugin build with one root config: supported with changes.
  - Evidence:
    - towncrier 26.9.0 resolved with `--exclude-newer 2026-09-05T00:00:00Z`.
    - `--dir` resolves `directory` and `filename` against the plugin folder.
    - `--yes` `git rm`'d the committed fragment and deleted the untracked generated one.
    - Declaring one type dropped the defaults, so a `feature` fragment went unrendered and stayed behind.
    - The default template turned the eval table into a broken bullet.
    - `--name` has no effect when `title_format` is set.
    - In the sandbox, uvx needed a writable `UV_TOOL_DIR`.
  - Plan change: all six types declared, a custom template, and the start marker in each `CHANGELOG.md` stub.
- `claude plugin tag` contract: supported.
  - Evidence, on claude 2.1.332:
    - It creates an annotated `<name>--v<plugin.json version>` tag at HEAD.
    - It exits 1 on an entry mismatch, a changed `plugin.json`, or an existing tag.
    - It ignores the top-level marketplace version.
    - It doesn't push without `--push`.
    - It honors a user-level `tag.gpgsign`.
    - A real run hangs inside the Bash sandbox.
  - Plan change: `release.py` runs its own full `git status --porcelain` check, because the command's dirty-tree check misses untracked files and paths outside the plugin. The tag command is injected for tests, and the docs say to run the release outside the sandbox.
- End-to-end fixture release under unittest: supported.
  - Evidence:
    - `GIT_CONFIG_COUNT` environment overrides turned off a simulated signing config for both commit and tag.
    - `:!` and `:(exclude)` agree.
    - A scored commit missing from the history makes `git log` exit 128.
    - Injecting `RELEASE_CHECK_CMD` and `RELEASE_TAG_CMD` worked.
    - `uvx towncrier` took 3.5 s cold and 0.1 s warm.
  - Plan change: a clear message on exit 128, and injected commands.

## Architect review

- Important: recovery after a failure printed one restore command, which is wrong once the commit succeeds and the tag fails -> amended: recovery messages by phase, plus a failing-tag test.
- Important: the "no fragment" refusal accepted misnamed files that towncrier silently skips, and contributor-written `eval` fragments -> amended: fragment names are matched against a pattern in the refusal phase, with refusal-matrix cases.
- Important: the end-to-end fixture didn't say where its towncrier config, template, and command came from, and could test a copy -> amended: the fixture copies the committed `towncrier.toml` and template at the same depth, and reads `TOWNCRIER` from the Makefile.
- Important: the one-plugin fixture couldn't show that other plugins stay untouched -> amended: a two-plugin fixture, and a one-line marketplace diff assertion.
- Important: `CLAUDE.md` line 5, the lint and format rows, and the `make check` sample would go stale -> amended: step 4 updates all three.
- Nit: `TOWNCRIER` had no default, and command splitting was unspecified -> amended: the release refuses when `TOWNCRIER` is unset; commands go through `shlex.split` with no shell.
- Nit: a temporary `UV_TOOL_DIR` isolates nothing -> not amended: the plan no longer sets it in tests. The experiment found uvx needs a writable `UV_TOOL_DIR` only inside the Claude sandbox, which the build step handles at run time, not in the test code.
- Nit: the missing-argument cases and "never pushes" were untested -> amended: Verification calls the target without `PLUGIN` and without `VERSION`, and tests check for no `--push` and no `git push`.
- Nit: an environment override could silently skip `make check` in a real release -> amended: `release.py` prints `using override: <command>`.
