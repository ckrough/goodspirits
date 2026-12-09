# Comparison

Base commit: `36eab2e`. Records: all six (sorrel, fennel, briar, yarrow, hazel, thistle), 3 runs per copy, 18 drafts per copy. Writer `claude-sonnet-5-5`, judge `claude-opus-5-5`.

## Clean room

Every writer run used a separate `CLAUDE_CONFIG_DIR` holding only a login and `syncClaudeAiPlugins: false`, with `--setting-sources user`, `--strict-mcp-config`, and `--no-session-persistence`. It ran from an empty temporary folder holding only the dog's record, loaded only the copy under test with `--plugin-dir`, and could use Read, Glob, Grep, Skill, Write, Edit, and `python3` through Bash, so `check_draft.py` ran. Each run's init event was checked for plugins other than the copy under test and Claude Code's built-ins. The paired reading, the edit drafting, and every judge ran through `claude -p` with no settings sources, MCP servers, slash commands, or tools.

## Merge rule

An edit merges when its edited skill shows the behavior in at least 6 more of its 18 drafts than base does, the operator judges the behavior an improvement where it appears, and `record-fidelity` does not fall.

## Results

### Behavior rate

An isolated judge checked each draft for the edit's behavior.

| Edit | Behavior | Base | Edited | Difference |
|---|---|---|---|---|
| 5 | shelter-only wariness stays out of the present tense | 12/18 | 18/18 | +6 |
| 6 | says who is working on a struggle or skill | 2/18 | 14/18 | +12 |
| 7 | the other-dogs line opens with a verdict | 3/18 | 12/18 | +9 |
| 8 | each GOOD TO KNOW concern is qualified | 9/18 | 14/18 | +5 |

### Record fidelity

`record-fidelity` passes out of 18, one judge vote per draft: base 3, edit 5 6, edit 6 5, edit 7 9, edit 8 8. No edit falls below base.

Of edit 6's 14 lines naming who is working on something, 12 trace to the record. In two of briar's runs, the drafts attach the behavior team's work to her excitement leaving the kennel, while the record shows the work on her harness sensitivity. That is a fused detail the edit introduced.

Edit 5 mostly drops door-only wariness rather than moving it into the past, so it adds few claims. Checked by hand: sorrel's "it has eased over months of walks" traces to the foster's note that leash reactivity improved over three months; hazel's "barks at the dogs and people he passes on walks" traces to a previous owner's report. In all three yarrow drafts the edit replaced the door hesitation with a line that she walks up to people she meets outside. One entry supports it ("very friendly and comfortable around people"), and a volunteer's entry that she needed several introductions before she approached is left off. That is the risk the rule carries: with the wariness dropped, the positive line can say more than the record.

Edit 7's twelve verdicts all rest on the "Good with Dogs" tag that each of the six records carries, which the rule accepts as support. Fennel's verdict sits beside rough play the record calls dominant, worded as base worded it.

### Operator's read

The operator read, for each edit, the run-1 sentence that changed for each dog where base and edited drafts differed (2 dogs for edit 5, 5 for edit 6, 4 for edit 7), and judged the behavior an improvement for all three. Edit 8 was not read, because it missed the rate gate.

| Edit | Verdict |
|---|---|
| 5 | improvement |
| 6 | improvement |
| 7 | improvement |

## Decision

Edits 5, 6, and 7 meet the merge rule. Edit 8 is rejected: its behavior rose by 5 of 18 drafts, one short of the gate. The three merged edits were tested one at a time, not together. They apply to the base without overlapping text, and the branch's skill files after the three commits match a copy with all three applied. The operator declined a writer run of the three together.
