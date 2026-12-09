# De-identification

Each change made to text that this pass commits or uploads, named by its ISO/IEC 20889 technique, following NIST SP 800-188.

## Pass records

| Field | Technique | Applied to |
|---|---|---|
| Dog names | pseudonymization | Every pass file names a dog only by its pseudonym |
| Calendar dates | suppression | Pass files carry no dates. Approvals are day offsets from the folder's date |
| Shelter name, staff and volunteer names, shelter IDs | suppression | None appear in a pass file |

## Uploads

| Upload | Field | Technique |
|---|---|---|
| Paired reading and edit drafting (isolated `claude -p` calls) | Dog name in the human profiles and drafts | pseudonymization: `[Name]` |
| The operator's behavior-read page | Dog names, playmates' names, shelter name | pseudonymization: each dog's pseudonym, Rook, Wren, `[Shelter]` |

## Skill excerpts

Phrases from the human profiles that the edits quote as examples. None names an animal, person, place, or date.

| Edit | Phrase | From | Operator review | Shelter permission |
|---|---|---|---|---|
| 5 | "hung back from new people when [she] arrived, and has been warming up to them faster" | yarrow | approved, pass day 0 | granted by the operator, pass day 0 |
| 6 | "a trainer is working with him on that" | hazel | approved, pass day 0 | granted by the operator, pass day 0 |
| 6 | "her foster is working on more cues" | thistle | approved, pass day 0 | granted by the operator, pass day 0 |
| 7 | "has met other dogs and done well"; "has lived with other dogs and played well with dogs at the shelter" | yarrow; hazel | approved, pass day 0 | granted by the operator, pass day 0 |
| 8 | "given the chance" | thistle | approved, pass day 0 | granted by the operator, pass day 0 |
