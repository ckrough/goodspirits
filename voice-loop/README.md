# Voice analysis loop

This folder holds the maintainer steps for learning the adoption-profile voice from profiles that FOHA staff or volunteers wrote, and for testing whether a change to the skill makes its drafts read more naturally. It sits outside the plugin folder, so a marketplace install does not copy it and its files never enter a release's `plugin_files`. Only `references/voice-examples.md` and edits to the skill's own files ship.

Each run of the loop is one pass. A pass is recorded in `voice-loop/passes/<YYYY-MM-DD>/`, de-identified and committed. The raw material lives in `voice-loop/corpus/`, which `.gitignore` excludes: it holds real profiles and records, so it is never committed.

The steps below run in order. Commands that start `claude` or `make eval` make paid model calls and cannot start their agents inside the Claude sandbox. A Claude session isolated in a worktree also refuses any command containing `claude plugin eval`, `!` commands included, so run them in a separate terminal, such as a Rex pane split beside the session, from the worktree root.

## 1. Choose the corpus and the split

1. **Collect 10 profiles** written by FOHA staff or volunteers, with each dog's record, one file per dog, named by a pseudonym: `corpus/profiles/<pseudonym>.md` and `corpus/records/<pseudonym>.md`, with the pseudonym-to-name key in `corpus/key.md`. Each profile is one the operator judges a good write-up, written by a person or drafted with an earlier version of this skill and heavily edited by a person before publishing. A ShelterLuv memos `.webarchive` converts to a record by reading its `WebMainResource` HTML; drop the Kennel Card / Website Memo section, which holds the published profile, and the ID and microchip lines, and order the entries by date. Keep the exports in `corpus/records/source/`.
2. **Split them 7 and 3.** The 7 are analyzed. The 3 are held out: no one reads them for findings, and no excerpt from them enters the skill.
3. **Draft the negatives.** Run the current skill on the records of the analyzed dogs (3 to 5 of them) on its pinned model, `claude-sonnet-5-5`, one run each, and copy each `profile.md` to `corpus/negatives/`. Each negative case sits in the base copy's `negative-cases/case-<pseudonym>/` with `prompt.md` (`runs: 1`), `case.yaml`, `fixture.sh`, `resources/record.md`, and `graders/profile-saved.md`. `--case` takes one case name, so run each case on its own. Keep the 3 to 5 that read as stiff. These are the stilted drafts that a finding must not also describe.

Layout of `corpus/`:

| Path | Holds |
|---|---|
| `key.md` | The pseudonym-to-name key |
| `profiles/<pseudonym>.md` | A profile the operator judges good |
| `records/<pseudonym>.md` | That dog's record |
| `records/source/` | The ShelterLuv exports the records came from |
| `negatives/` | The kept stilted drafts |
| `brand-voice/input/` | The 7 analyzed profiles with names replaced, for upload |
| `brand-voice/` | Brand Voice's generated guide |
| `base/plugins/adoption-profile-writing/` | The base copy of the plugin, with `voice-cases/` and `negative-cases/` added |
| `edit-<n>/` | `edit.patch` and the edited copy of the plugin |
| `results/<copy>/` | One eval run's output |
| `blind/` | The blind-read drafts and `key.md` |

## 2. Run Brand Voice

1. Install the Brand Voice plugin in a separate Claude session, never in this repository's settings.
2. Run its `guideline-generation` on the 7 analyzed profiles uploaded as documents, from `corpus/brand-voice/input/`, where each dog's name is `[Name]` and the shelter's is `[Shelter]`. Give it no discover-brand output and no Gong, Granola, or Notion input.
3. Ask for observable features of the prose only: sentence length and shape, how sections open, how sentences connect, which constructions recur.
4. Save its guide to `corpus/brand-voice/`. Commit none of its text.

## 3. Gate the findings

Read each Brand Voice finding against the 7 analyzed profiles and the negatives, by hand. Restate it in our own words in `findings.md`, with:

- `n/7`: how many analyzed profiles show it
- whether any negative shows it
- its confidence

**A finding is High when at least 3 of the 7 profiles show it and no negative does.** Only High findings become edits.

## 4. Draft the edits

One edit per High finding, in this order of preference: a paired example, then a rule deletion, then a rewording.

- **Paired example.** One `<example>` block in `references/voice-examples.md` holding a `<human>` excerpt from an analyzed profile and a `<stilted>` excerpt of the same content from a negative, followed by one sentence on what the human version does, stated as what to do. The pairs vary in openings, length, and phrasing, and draw on at least two of the four sections.
- **Rule deletion or rewording.** A change to `SKILL.md` or `references/profile-template.md`. If it rewords the `## Example` card in the template, rerun `tests/test_check_draft.py` against the edited copy.

Save each edit as a patch against `<base>`, the last commit before any skill edit, as `corpus/edit-<n>/edit.patch`. A pair's patch creates `voice-examples.md` with that one pair and adds the `SKILL.md` pointers in procedure step 4 and in the References table.

Show each edit to the operator. De-identify every excerpt to NIST SP 800-188 and add a row to `deidentification.md` naming each change by its ISO/IEC 20889 technique (pseudonymization, generalization, suppression), with the operator's review and the shelter's permission. Record the edit's type, finding, and approval in `edits.md`. The pass folder holds no calendar dates, so approval is a day offset from the folder's date ("pass day 0", "pass day 2"). Nothing is committed to the skill before the approval is recorded.

## 5. Compare the held-out dogs

**Copies.** Build the base copy from `<base>`, and one edited copy per edit, so each edit is scored alone:

```
mkdir -p voice-loop/corpus/base
git archive <base> plugins/adoption-profile-writing | tar -x -C voice-loop/corpus/base
cp -R voice-loop/corpus/base voice-loop/corpus/edit-<n>
git apply --directory=voice-loop/corpus/edit-<n> voice-loop/corpus/edit-<n>/edit.patch
```

**Cases.** Each held-out dog gets `voice-cases/case-<pseudonym>/` in the base copy, copied unchanged into every edited copy. It holds:

- the 14 shared graders copied unchanged from `evals/case-juniper/graders/`: `profile-saved`, `skill-fired`, the four `heading-*`, and the eight `rubric-*`
- `matches-ideal.md`, with the dog's human profile as the ideal and 3 to 5 required facts from the profile and the record, confirmed by the operator before the base run and reused unchanged
- `record-fidelity.md`, with the dog's record, built as the main README's "To add a case" describes
- `fixture.sh` and `case.yaml`, copied
- `prompt.md`, naming the dog

**Probe, then run.** Before more paid runs, run one negative case from the base copy once, with `--eval-dir negative-cases --ablation none --runs 1 --keep-temp --json voice-loop/corpus/results/probe.json` and the model and trust flags below. The JSON does not hold the draft: it is the content of the writer's last `Write` call to `profile.md` in the kept workspace's `out/trace.jsonl`, at the `/private/tmp/e-*` path the run prints. Do not run git anywhere inside a kept workspace. Confirm that the trace holds `profile.md`, that the transcript reads the skill from the copy's path and not from an installed plugin, and that the run used `claude-sonnet-5-5`. Stop if any check fails.

Run the base copy, then each edited copy:

```
claude plugin eval voice-loop/corpus/<copy>/plugins/adoption-profile-writing \
    --eval-dir voice-cases --ablation none --runs 3 --model claude-sonnet-5-5 \
    --judge-model claude-opus-5-5 --threshold 0 --no-publish --scaffold \
    --trust-plugin --allow-tools Write --keep-temp \
    --output-dir voice-loop/corpus/results/<copy>
```

**Five results per dog and per edit**, recorded in `comparison.md`. The grader score is the mean over the 3 runs of a case. The other four use the first run's `profile.md` from each arm.

1. **Grader score**, with each grader's verdict.
2. **Fact trace.** The `record-fidelity` verdict. Confirm each detail it reports as untraced by hand against the record, and note whether the base draft had it too.
3. **`diogenes:audit`** on both drafts, run in a session where diogenes is enabled. It is naturalness evidence, not an accuracy check.
4. **Two-order Opus comparison.** Run `claude -p --model claude-opus-5-5` once with the base draft as A and the edited draft as B, and once reversed, asking which reads more natural against the criteria below. A verdict counts only when it holds in both orders.
5. **Blind read.** Pick each dog's order with `shuf -n1 -e A B`, write the pairing to `corpus/blind/key.md`, and show the operator the drafts as A and B. The agent does not open or mention the key until the operator's verdict is in `comparison.md`.

### Naturalness criteria

Fixed before any redraft is read, and copied into `comparison.md` ahead of the first result:

- sentences of varied length and shape
- sentences that lead into each other rather than standing as a list
- section openings that differ from each other
- no stock constructions repeated across cards
- the register of the human profiles in the corpus
- reads as engaging and attractive to an adopter

## 6. Decide what merges

**An edit merges only when** the operator's blind read finds the edited draft more natural for all 3 held-out dogs, and none of the 3 has a lower grader score, a new untraced detail, or a worse `diogenes:audit` verdict. Three dogs give directional evidence, not a statistical result, so an edit that helps two dogs and leaves the third unchanged is rejected.

1. Mark each edit `merged` or `rejected` in `edits.md`, with the reason for each rejection.
2. Apply each kept patch to the branch as its own commit, in order, with `make check` passing before each commit. A rejected edit never enters branch history.
3. **Bundle check.** Redraft the 3 held-out dogs once from a copy of the branch's `HEAD` and rerun all five results. On a regression, the operator chooses which edit to drop. Drop it with `git revert`, record it, and repeat the check.
4. Write `plugins/adoption-profile-writing/changelog.d/16.feature.md` for a volunteer reading the changelog, and have the operator review the pass folder and `voice-examples.md` for de-identification.
5. Before the next release, run `! make eval` and `make eval-record` on the merged skill, so the changelog shows the changes as covered.

## Pass records

A pass folder holds five files: `corpus.md` (pseudonyms, the split, which records the negatives came from), `findings.md`, `edits.md`, `comparison.md`, and `deidentification.md`. No file names a real animal, person, shelter, or shelter ID, and none holds a calendar date or a year beyond the folder's own name. Cite sources without years, as the main README's "To add a case" requires. `tests/test_voice_loop.py` checks the five files and the absence of dates.
