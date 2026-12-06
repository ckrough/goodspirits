# Edits

Each edit is a patch against the base commit, kept in the ignored corpus as `edit-<n>/edit.patch` until the comparison decides. Approval is a day offset from this folder's date.

| Edit | Type | Source | Files | Approved | Outcome |
|---|---|---|---|---|---|
| 1 | paired example | finding 5: ABOUT opens by handing the reader an action the dog answers | creates `references/voice-examples.md` (pair from thistle and negative-thistle); `SKILL.md` pointers in procedure step 4 and the References table | pass day 0 | pending |
| 2 | paired example | finding 12: a later section returns to a detail from an earlier one | creates `references/voice-examples.md` (pair from thistle and negative-thistle); same `SKILL.md` pointers | pass day 0 | pending |
| 3 | paired example | finding 13: a characterization credited to the volunteers who walk the dog | creates `references/voice-examples.md` (pair from yarrow and negative-yarrow); same `SKILL.md` pointers | pass day 0 | pending |
| 4 | rewording | operator direction: write in the active voice. Not a Brand Voice finding, so it did not pass the finding gate | `SKILL.md`: a new active-voice language rule, and the unknowns in the struggle-counting rule and "Before you return" step 4; `references/profile-template.md`: the unknowns in the cats-and-children guidance, the topic-coverage note, the example card, and its annotation | pass day 0 | pending |

## Notes from the operator's review

- Pair 2's human excerpt says the dog will roll in smelly things given the chance, which reads as a prediction the skill otherwise rules out. The operator approved it as it stands.
- Pair 3's human excerpt carries trait words (goofy, playful), now credited to volunteers. The operator approved it as it stands.
- Edit 4 rewords one sentence of the template's example card. The card still passes `check_draft.py` with the placeholders filled, as `tests/test_check_draft.py` fills them.
