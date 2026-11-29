"""Release one plugin: check the version, fold news fragments into its changelog, commit, and tag.

Standard library only. `make release PLUGIN=<name> VERSION=X.Y.Z` runs this script.
"""

from __future__ import annotations

import json
import re
import subprocess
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


def pinned_model(plugin_dir: Path) -> str:
    """Return the one `model:` the plugin's skills pin, refusing when there is none or more than one."""
    models = set()
    for skill in sorted(Path(plugin_dir).glob("skills/*/SKILL.md")):
        text = skill.read_text(encoding="utf-8")
        frontmatter = text.split("---", 2)[1] if text.startswith("---") else ""
        for line in frontmatter.splitlines():
            if line.startswith("model:"):
                models.add(line.partition(":")[2].strip().strip("'\""))
    if not models:
        raise ReleaseError(f"no skill in {plugin_dir} pins a model, so no eval summary can be paired")
    if len(models) > 1:
        raise ReleaseError(f"the skills in {plugin_dir} pin more than one model: {', '.join(sorted(models))}")
    return models.pop()


def paired_summary(plugin_dir: Path, model: str) -> Path:
    """Return the newest evals/history summary, by `started_at`, whose writer `model` matches."""
    best: tuple[str, Path] | None = None
    for path in sorted((Path(plugin_dir) / "evals/history").glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("model") == model and (best is None or data["started_at"] > best[0]):
            best = (data["started_at"], path)
    if best is None:
        raise ReleaseError(f"{plugin_dir}/evals/history holds no summary for the pinned model {model}")
    return best[1]


def uncovered_commits(plugin_dir: Path, scored_commit: str, repo: Path | None = None) -> list[tuple[str, str]]:
    """List (short hash, subject) of commits after `scored_commit` that change plugin behavior."""
    plugin_dir = Path(plugin_dir)
    repo = Path(repo) if repo else plugin_dir.parent.parent
    rel = plugin_dir.resolve().relative_to(repo.resolve()).as_posix()
    result = subprocess.run(
        [
            "git", "log", "--format=%h %s", f"{scored_commit}..HEAD", "--", rel,
            f":(exclude){rel}/evals/history", f":(exclude){rel}/changelog.d", f":(exclude){rel}/CHANGELOG.md",
        ],
        cwd=repo, capture_output=True, text=True, check=False,
    )  # fmt: skip
    if result.returncode == 128:
        raise ReleaseError(
            f"the scored commit {scored_commit[:12]} is not in this clone's history (a shallow clone, for example); "
            f"fetch full history and rerun. git said: {result.stderr.strip()}"
        )
    if result.returncode:
        raise ReleaseError(f"git log failed: {result.stderr.strip()}")
    return [tuple(line.split(" ", 1)) for line in result.stdout.splitlines() if line]  # type: ignore[misc]


def eval_block(plugin_dir: Path, summary: Path, uncovered: list[tuple[str, str]]) -> str:
    """Render the eval score block the changelog carries for a release."""
    data = json.loads(summary.read_text(encoding="utf-8"))
    lines = [
        f"Summary file: `{summary.name}`",
        f"Writer model: `{data['model']}`; judge model: `{data['judge_model']}`; scored commit: `{data['commit'][:12]}`",
        "",
        "| case | with skill | without skill | delta |",
        "|---|---|---|---|",
    ]
    for case, row in data["cases"].items():
        lines.append(f"| {case} | {row['score_with']:.2f} | {row['score_without']:.2f} | {row['delta']:+.2f} |")
    lines.append("")
    if uncovered:
        lines.append("Commits after the scored commit that change the plugin:")
        lines.append("")
        lines.extend(f"- `{short}` {subject}" for short, subject in uncovered)
    else:
        lines.append("The summary covers this release.")
    return "\n".join(lines) + "\n"


class ReleaseError(Exception):
    """A refusal or failure with a message for the maintainer."""
