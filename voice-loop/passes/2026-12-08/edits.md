# Edits

Each edit is a patch against the base commit, kept in the ignored corpus as `edit-<n>/edit.patch` until the comparison decides. An isolated `claude-opus-5-5` call drafted each one from the skill's files and the behavior, quoting the existing rules it touches; the agent built each copy and checked that `SKILL.md` stays under 500 lines and the template's example card still passes `check_draft.py`. Approval is a day offset from this folder's date.

| Edit | Type | Behavior | Files | Approved | Outcome |
|---|---|---|---|---|---|
| 5 | rule and rewording | finding 1: shelter-only wariness stays out of the present tense | `SKILL.md`: a new rule, a "Before you return" check, and five examples that set the dog at its door reworded; `references/profile-template.md`: two examples reworded | pass day 0 | merged: behavior +6 of 18, operator judged it an improvement, `record-fidelity` 6 vs 3 |
| 6 | rule | finding 2: say who is working on a struggle or a skill being learned, only when the newest entry shows it | `SKILL.md`: a new rule, the positive-phrasing list, the struggle-count note, and a "Before you return" check; `references/profile-template.md`: TRAINING and GOOD TO KNOW guidance | pass day 0 | merged: behavior +12 of 18, operator judged it an improvement, `record-fidelity` 5 vs 3; two briar runs fused the work to the wrong behavior |
| 7 | rewording | finding 3: the other-dogs line opens with a verdict tied to a setting | `references/profile-template.md`: the HOUSEHOLD FIT dogs guidance, the example card's dogs sentence, and its word count | pass day 0 | merged: behavior +9 of 18, operator judged it an improvement, `record-fidelity` 9 vs 3 |
| 8 | rule and rewording | finding 4: qualify each struggle with when or how often it happens | `SKILL.md`: a new rule and one plain-words row; `references/profile-template.md`: GOOD TO KNOW guidance, two example-card struggles, and its word counts | pass day 0 | rejected: behavior +5 of 18, one short of the gate |
