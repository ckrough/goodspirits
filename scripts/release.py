"""Release one plugin: check the version, fold news fragments into its changelog, commit, and tag.

Standard library only. `make release PLUGIN=<name> VERSION=X.Y.Z` runs this script.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import NamedTuple

# The official SemVer 2.0.0 regular expression, https://semver.org.
SEMVER = re.compile(
    r"^(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)"
    r"(?:-(?P<prerelease>(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+(?P<build>[0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?",
    re.ASCII,
)


class Version(NamedTuple):
    major: int
    minor: int
    patch: int
    prerelease: tuple[str, ...]
    build: tuple[str, ...]


def parse_semver(text: str) -> Version:
    """Parse a SemVer 2.0.0 string, raising ValueError when it does not match the grammar."""
    match = SEMVER.fullmatch(text)
    if not match:
        raise ValueError(f"{text!r} is not a valid SemVer 2.0.0 version")
    return Version(
        int(match["major"]),
        int(match["minor"]),
        int(match["patch"]),
        tuple(match["prerelease"].split(".")) if match["prerelease"] else (),
        tuple(match["build"].split(".")) if match["build"] else (),
    )


def _compare_identifier(a: str, b: str) -> int:
    a_numeric, b_numeric = a.isdigit(), b.isdigit()
    if a_numeric and b_numeric:
        return (int(a) > int(b)) - (int(a) < int(b))
    if a_numeric != b_numeric:
        return -1 if a_numeric else 1  # numeric identifiers sort below alphanumeric ones
    return (a > b) - (a < b)


def compare(a: Version, b: Version) -> int:
    """Return -1, 0, or 1 by SemVer rule 11. Build metadata is ignored."""
    for x, y in zip(a[:3], b[:3]):
        if x != y:
            return -1 if x < y else 1
    if a.prerelease != b.prerelease:
        if not a.prerelease:
            return 1  # a release sorts above its pre-releases
        if not b.prerelease:
            return -1
        for x, y in zip(a.prerelease, b.prerelease):
            result = _compare_identifier(x, y)
            if result:
                return result
        return (len(a.prerelease) > len(b.prerelease)) - (len(a.prerelease) < len(b.prerelease))
    return 0


def precedes(a: Version, b: Version) -> bool:
    """True when `a` has lower precedence than `b` under SemVer rule 11."""
    return compare(a, b) < 0


def plugin_versions(root: Path) -> list[tuple[str, str, str]]:
    """Return (name, plugin.json version, marketplace entry version) for every marketplace plugin."""
    root = Path(root)
    marketplace = json.loads((root / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
    rows = []
    for entry in marketplace["plugins"]:
        manifest = root / entry["source"] / ".claude-plugin/plugin.json"
        plugin = json.loads(manifest.read_text(encoding="utf-8"))
        rows.append((entry["name"], plugin["version"], entry["version"]))
    return rows
