# Changelog

<!-- towncrier release notes start -->

## 0.5.1 (2026-11-29)

### Miscellaneous

- The plugin now keeps a changelog, starting with this release.

### Eval score

Summary file: `2026-11-25T13-27-21Z_4274baf282de_claude-sonnet-5-5.json`

Writer model: `claude-sonnet-5-5`; judge model: `claude-opus-5-5`; scored commit: `4274baf282de`

| case | with skill | without skill | delta |
|---|---|---|---|
| case-bramble | 0.81 | 0.50 | +0.31 |
| case-clover | 0.80 | 0.25 | +0.55 |
| case-juniper | 0.80 | 0.36 | +0.44 |
| case-marlow | 0.78 | 0.23 | +0.56 |
| case-tansy | 0.88 | 0.24 | +0.65 |

Commits after the scored commit that change the plugin:

- `2ad8562` Build an eval set for the profile-writing skill (#17)
- `55eb0e6` Write install docs an agent can follow for laypeople (#15)
