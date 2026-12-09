# Comparison

Base commit: `36eab2e`. Held-out dogs: sorrel, fennel, briar. Writer `claude-sonnet-5-5`, judge `claude-opus-5-5`, 3 runs per case.

## Naturalness criteria

Fixed before any redraft was read. The operator added the last one before any redraft was read.

- sentences of varied length and shape
- sentences that lead into each other rather than standing as a list
- section openings that differ from each other
- no stock constructions repeated across cards
- the register of the human profiles in the corpus
- reads as engaging and attractive to an adopter

## Results

### 1. Grader score

Mean over 3 runs.

| Copy | sorrel | fennel | briar |
|---|---|---|---|
| base | .770 | .736 | .747 |
| edit 1 | .759 | .747 | .782 |
| edit 2 | .828 | .759 | .851 |
| edit 3 | .770 | .713 | .724 |
| edit 4 | .724 | .678 | .701 |

Single runs range from .62 to .90, and one grader verdict flipping moves a run by .07 to .10, so a difference under about .10 between copies is within run-to-run spread.

### 2. Fact trace

`record-fidelity` passed in 6 of 9 base runs, and in 4, 6, 3, and 4 of 9 runs for edits 1 to 4. On the first runs, Opus replayed each failed grader with its criteria and gave reasons, and each untraced detail was checked by hand against the record.

| Copy | Dog | Untraced detail | In base run 1 too |
|---|---|---|---|
| base | fennel | a treat named as the favorite, where the record names it once, as a kennel lure | n/a |
| edit 1 | briar | a growl when a harness goes over her head; the record has wariness, a small sound at the leash clip, and snapping during harness training | no |
| edit 2 | fennel | the favorite treat; the first minutes with a new person built from a yard session with a volunteer he knew and a separate twenty-minute warm-up; one trail walk made into "every smell" | the treat only |
| edit 3 | fennel | the favorite treat; chasing in groups | yes |
| edit 3 | briar | knocking into people credited to bounding up to them; the record credits it to following close | no |
| edit 4 | sorrel | a growl at dogs that came in too excited; the record says she was spooked by them, and the growls were with another dog | no |

Each edit has at least one new untraced detail on one dog. The edit 4 briar draft also leaves out two required facts, the harness reaction and one cue; that is an omission, which `record-fidelity` allows.

### 3. diogenes:audit

| Copy | sorrel | fennel | briar |
|---|---|---|---|
| base | human-voice | human-voice | human-voice |
| edit 1 | ai-assisted-but-natural | ai-assisted-but-natural | human-voice |
| edit 2 | human-voice | human-voice | ai-assisted-but-natural |
| edit 3 | human-voice | human-voice | human-voice |
| edit 4 | human-voice | human-voice | human-voice |

Edits 1 and 2 are worse than base on at least one dog. The audit cites stacked coordination, vague quantifiers ("several dogs", "a few minutes"), and unattributed generalizations in those drafts.

### 4. Two-order Opus comparison

Each cell names the draft Opus found more natural in both orders. No pair split between orders.

| Edit | sorrel | fennel | briar |
|---|---|---|---|
| 1 | base | base | base |
| 2 | base | base | base |
| 3 | base | base | base |
| 4 | base | base | edit |

Opus cited the imperative opener the pairs teach appearing two or three times in one draft ("Hand her a tug rope and…", "Sit with her on a bench and…"), the full name repeated at the start of sections, and one-line facts left on their own. For edit 4 on briar it cited "no one has seen her with cats yet" as warmer than "has not been observed with cats". The comparison set one base draft per dog against each edit, so a strong base run 1 counts against all four edits.

The fifth criterion was given to Opus as "the register of a human volunteer writing a shelter adoption profile", because Opus did not see the corpus.

### 5. Blind read

The operator's verdicts, recorded before the key was opened. Each pair set base and edit run-1 drafts as A and B in a random order.

| Pair | Verdict | Operator's note |
|---|---|---|
| edit 1 sorrel | A | A tells a story, B lists behaviors |
| edit 1 fennel | A | A leads through the narrative naturally, building a visual for the reader. B just dumps scenarios without a cohesive flow. |
| edit 1 briar | A | A is a more natural story, painting a picture of the dog and its environment and style. |
| edit 2 sorrel | A | B is trying too hard |
| edit 2 fennel | B | A sounds like an instruction manual, directing the reader on what to do (give a few minutes to sniff around) followed by the reaction they will get. B sounds like a story about the dog and its days at the shelter or foster. |
| edit 2 briar | A | A is funnier, cuter, and more engaging: I want to meet that dog. B is OK, but less enticing. |
| edit 3 sorrel | no difference | |
| edit 3 fennel | B | B is a gentler story |
| edit 3 briar | no difference | |
| edit 4 sorrel | A | A is more narrative and story telling |
| edit 4 fennel | B | B is more natural, A sounds like someone speaking a foreign language |
| edit 4 briar | B | A sounds more like a list of facts, B sounds more like a story |

Mapped through the key after the verdicts above were recorded:

| Edit | sorrel | fennel | briar | Edit preferred |
|---|---|---|---|---|
| 1 | base | edit | base | 1 of 3 |
| 2 | base | edit | base | 1 of 3 |
| 3 | no difference | edit | no difference | 1 of 3 |
| 4 | base | base | edit | 1 of 3 |

Every note names the same quality: the preferred draft reads as a story about the dog, and the other as a list of behaviors or a set of instructions. The base fennel draft lost to edits 1, 2, and 3; its imperative opener ("Give him a few minutes to sniff around a fenced yard and he turns loose and wiggly") is the sentence the operator called an instruction manual.

## Decision

No edit is preferred for all 3 held-out dogs in the blind read, so all four are rejected under requirement 15. Each also has a new untraced detail on one dog, and edits 1 and 2 have a worse `diogenes:audit` verdict on at least one dog. The eval-grader drops did not decide any edit, under the amendment in `edits.md`.

### Why graders failed

Opus replayed each LLM grader that failed on a first-run draft and gave reasons.

- **`matches-ideal` fails on all 15 first-run drafts, for a skill rule.** Required fact 1 in each case is the ideal's placement limit ("would do best in a home without children under 13"; for fennel, facts 1 and 2). `SKILL.md` tells the writer to describe the behavior behind a limit and leave the limit off, so no copy states it. The human ideals state the limit. Sorrel's fact 3 (does not like being left alone) is also missing from every copy. The judge also fails paraphrases that weaken a fact ("wary of harnesses" for "protests and pulls away").
- **`rubric-struggles` reads an imperative ABOUT opener as a handling instruction.** On base fennel it failed "Give him a few minutes to sniff around a fenced yard and he turns loose and wiggly" as an instruction like "let him come to you". The operator's blind read called the same sentence an instruction manual, so the grader's reading stands. Its other failures count three struggles where the skill allows two; base sorrel fails it in all 3 runs.
- **`rubric-opening-and-flow`** fails base and edit 4 briar for one sentence that joins house training to treat motivation, and base briar for an inventory opening. Those are skill faults, present in base. It also failed base fennel for "turns loose" as rubric wording, which is a grader fault.
- **Edit 4's lower scores** come from `rubric-opening-and-flow` on briar (the joined sentence above, also in base), a handling instruction on fennel ("warms up fastest when people ignore him and let him come over"), and `record-fidelity` on sorrel. None of these comes from the active-voice wording.

## Clean-room rerun

### Clean-room blind read

The operator's verdicts on the clean-room pairs, recorded before the key was opened. Each pair set a random base run against a random edit run, in a random A/B order.

| Pair | Verdict |
|---|---|
| edit 1 sorrel | B |
| edit 1 fennel | A |
| edit 1 briar | B |
| edit 2 sorrel | B |
| edit 2 fennel | A |
| edit 2 briar | B |
| edit 3 sorrel | A |
| edit 3 fennel | B |
| edit 3 briar | B |
| edit 4 sorrel | B |
| edit 4 fennel | B |
| edit 4 briar | no difference |

Mapped through the key after the verdicts above were recorded:

| Edit | sorrel | fennel | briar | Edit preferred |
|---|---|---|---|---|
| 1 | edit | edit | base | 2 of 3 |
| 2 | base | edit | base | 1 of 3 |
| 3 | base | edit | base | 1 of 3 |
| 4 | edit | base | no difference | 1 of 3 |

### How the clean room was confined

Each writer run used `CLAUDE_CONFIG_DIR` set to a fresh config folder holding only a login and `syncClaudeAiPlugins: false`, with `--setting-sources user`, `--strict-mcp-config`, and `--no-session-persistence`. It ran from an empty temporary folder holding only the dog's record, loaded only the copy under test with `--plugin-dir`, and could use Read, Glob, Grep, Skill, Write, Edit, and `python3` through Bash, so the skill's checker ran in every run. The first attempt loaded seven plugins synced from the operator's claude.ai account; its 45 drafts were set aside and every run was repeated with plugin sync off. Graders and comparisons ran through `claude -p` with no settings sources, MCP servers, slash commands, or tools.

### Clean-room grader score

Mean over 3 runs, one judge vote per LLM grader (the eval used three), so these compare across copies but not with the eval's scores above.

| Copy | sorrel | fennel | briar |
|---|---|---|---|
| base | .736 | .644 | .690 |
| edit 1 | .862 | .713 | .747 |
| edit 2 | .759 | .713 | .713 |
| edit 3 | .839 | .701 | .782 |
| edit 4 | .805 | .782 | .770 |

`record-fidelity` passed in 1, 5, 1, 3, and 5 of 9 runs for base and edits 1 to 4. Most base failures soften a struggle the record states strongly. `matches-ideal` failed in all 45 runs, for the placement-limit rule described above.

### Clean-room two-order comparison

All 9 base-run and edit-run pairs per edit and dog, each judged in both orders. Counts are edit preferred : base preferred, with split pairs left out.

| Edit | sorrel | fennel | briar | Total |
|---|---|---|---|---|
| 1 | 2 : 5 | 4 : 3 | 5 : 1 | 11 : 9 |
| 2 | 2 : 6 | 6 : 2 | 3 : 4 | 11 : 12 |
| 3 | 2 : 6 | 2 : 6 | 2 : 4 | 6 : 16 |
| 4 | 0 : 8 | 4 : 2 | 2 : 6 | 6 : 16 |

### Clean-room decision

No edit is preferred for all 3 held-out dogs in the clean-room blind read either. Edit 1 is preferred for 2 of 3, and it is the only edit the two-order comparison favors overall. Under requirement 15 all four stay rejected.
