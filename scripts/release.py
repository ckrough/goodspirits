"""Release one plugin: check the version, fold news fragments into its changelog, commit, and tag.

Standard library only. `make release PLUGIN=<name> VERSION=X.Y.Z` runs this script.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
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


# Plugin paths that change without changing the skill under test; the recorder keeps the same list.
EXCLUDED = ("evals/history/", "evals/results/", "changelog.d/", "CHANGELOG.md")


def plugin_files(repo: Path, rel: str, rev: str) -> dict[str, str]:
    """Map each tracked file under `rel` at `rev` to its blob hash, keyed relative to `rel`, minus EXCLUDED."""
    result = subprocess.run(
        ["git", "ls-tree", "-r", "-z", rev, "--", rel], cwd=repo, capture_output=True, text=True, check=False
    )
    if result.returncode:
        raise ReleaseError(f"git ls-tree failed for {rev} under {rel}: {result.stderr.strip()}")
    files = {}
    for entry in result.stdout.split("\0"):
        if not entry:
            continue
        meta, _, path = entry.partition("\t")
        path = path.removeprefix(rel.rstrip("/") + "/")
        if not path.startswith(EXCLUDED):
            files[path] = meta.split()[2]
    return files


def uncovered_files(plugin_dir: Path, summary: Path, repo: Path | None = None) -> list[tuple[str, str]] | None:
    """List (change, path) for plugin files that differ from the state a summary scored, or None when unknown.

    The state is the summary's `plugin_files`, else the file map at its scored commit when that commit is in
    this clone. A change is `added`, `removed`, or `changed`.
    """
    data = json.loads(Path(summary).read_text(encoding="utf-8"))
    commit = data.get("commit", "")
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{7,40}", commit):
        raise ReleaseError(f"the summary's scored commit {commit!r} is not a commit hash")
    plugin_dir = Path(plugin_dir)
    repo = Path(repo) if repo else plugin_dir.parent.parent
    rel = plugin_dir.resolve().relative_to(repo.resolve()).as_posix()
    scored = data.get("plugin_files")
    if scored is not None and not isinstance(scored, dict):
        raise ReleaseError(f"the summary's plugin_files is not a map of paths to hashes: {summary}")
    if scored is None:
        present = subprocess.run(
            ["git", "cat-file", "-e", f"{commit}^{{commit}}"], cwd=repo, capture_output=True, check=False
        )
        if present.returncode:
            return None
        scored = plugin_files(repo, rel, commit)
    current = plugin_files(repo, rel, "HEAD")
    changes = [("added", path) for path in current.keys() - scored.keys()]
    changes += [("removed", path) for path in scored.keys() - current.keys()]
    changes += [("changed", path) for path in current.keys() & scored.keys() if current[path] != scored[path]]
    return sorted(changes, key=lambda change: (change[1], change[0]))


def eval_block(plugin_dir: Path, summary: Path, uncovered: list[tuple[str, str]] | None) -> str:
    """Render the eval score block the changelog carries for a release."""
    data = json.loads(summary.read_text(encoding="utf-8"))
    lines = [
        f"Summary file: `{summary.name}`",
        "",
        f"Writer model: `{data['model']}`; judge model: `{data['judge_model']}`; scored commit: `{data['commit'][:12]}`",
        "",
        "| case | with skill | without skill | delta |",
        "|---|---|---|---|",
    ]
    for case, row in data["cases"].items():
        lines.append(f"| {case} | {row['score_with']:.2f} | {row['score_without']:.2f} | {row['delta']:+.2f} |")
    lines.append("")
    if uncovered is None:
        lines.append("Coverage unknown: this summary predates content fingerprints and its scored commit is not in this clone.")
    elif uncovered:
        lines.append("Plugin files that differ from the scored state:")
        lines.append("")
        lines.extend(f"- {change} `{path}`" for change, path in uncovered)
    else:
        lines.append("The summary covers this release.")
    return "\n".join(lines) + "\n"


class ReleaseError(Exception):
    """A refusal or failure with a message for the maintainer."""


FRAGMENT = re.compile(r"^(\d+|\+[\w.-]+)\.(feature|bugfix|doc|removal|misc)(\.\d+)?\.md$")


def run(command: list[str], root: Path, *, capture: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(command, cwd=root, capture_output=capture, text=True, check=False)


def run_configured(name: str, default: str, root: Path) -> subprocess.CompletedProcess:
    """Run the command in env var `name` (or `default`), split without a shell, announcing an override."""
    command = shlex.split(os.environ.get(name) or default)
    if os.environ.get(name):
        print(f"using override: {shlex.join(command)}")
    return run(command, root)


def write_version(path: Path, update) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    update(data)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def refuse_unless_ready(root: Path, plugin: str, version: str) -> tuple[str, Path]:
    """Run every refusal, writing nothing. Return the release block text and the plugin directory."""
    if not plugin or not version:
        raise ReleaseError("PLUGIN and VERSION are both required: make release PLUGIN=<name> VERSION=X.Y.Z")
    marketplace = json.loads((root / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
    entries = {entry["name"]: entry for entry in marketplace["plugins"]}
    if plugin not in entries:
        raise ReleaseError(f"{plugin!r} is not in the marketplace; known plugins: {', '.join(sorted(entries))}")
    if not os.environ.get("TOWNCRIER"):
        raise ReleaseError("TOWNCRIER is not set; run the release through `make release`, which sets it")
    new = parse_semver(version)
    plugin_dir = root / entries[plugin]["source"]
    current_text = json.loads((plugin_dir / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
    if not precedes(parse_semver(current_text), new):
        raise ReleaseError(f"version {version} does not have higher precedence than the current version {current_text}")
    if run(["git", "status", "--porcelain"], root, capture=True).stdout.strip():
        raise ReleaseError("the working tree is not clean; commit or remove changes, untracked files included")
    tag = f"{plugin}--v{version}"
    if run(["git", "tag", "--list", tag], root, capture=True).stdout.strip():
        raise ReleaseError(f"tag {tag} already exists")
    fragments_dir = plugin_dir / "changelog.d"
    names = sorted(p.name for p in fragments_dir.iterdir() if p.name != ".gitkeep") if fragments_dir.is_dir() else []
    bad = [name for name in names if not FRAGMENT.match(name)]
    if bad:
        raise ReleaseError(
            f"changelog.d holds files that are not news fragments: {', '.join(bad)}; "
            "name them <issue>.<type>.md or +<slug>.<type>.md with type feature, bugfix, doc, removal, or misc"
        )
    if not names:
        raise ReleaseError(f"{fragments_dir} holds no news fragment; add one before releasing")
    summary = paired_summary(plugin_dir, pinned_model(plugin_dir))
    return eval_block(plugin_dir, summary, uncovered_files(plugin_dir, summary, root)), plugin_dir


def release(root: Path, plugin: str, version: str) -> None:
    block, plugin_dir = refuse_unless_ready(root, plugin, version)
    rel = plugin_dir.relative_to(root).as_posix()

    if run_configured("RELEASE_CHECK_CMD", "make check", root).returncode:
        raise ReleaseError("the check failed; nothing was changed")

    eval_fragment = plugin_dir / "changelog.d/+eval.eval.md"
    towncrier = shlex.split(os.environ["TOWNCRIER"]) + [
        "build", "--config", "towncrier.toml", "--dir", rel, "--version", version, "--yes",
    ]  # fmt: skip
    restore = f"git restore --staged --worktree .   # also brings back the fragments towncrier removed\nrm -f {rel}/changelog.d/+eval.eval.md"
    try:
        write_version(plugin_dir / ".claude-plugin/plugin.json", lambda data: data.update(version=version))

        def set_entry(data: dict) -> None:
            for entry in data["plugins"]:
                if entry["name"] == plugin:
                    entry["version"] = version

        write_version(root / ".claude-plugin/marketplace.json", set_entry)
        eval_fragment.write_text(block, encoding="utf-8")
        steps = [
            towncrier,
            ["git", "add", f"{rel}/.claude-plugin/plugin.json", ".claude-plugin/marketplace.json", f"{rel}/CHANGELOG.md", f"{rel}/changelog.d"],
            ["git", "commit", "-m", f"chore: release {plugin} {version}"],
        ]
        for step in steps:
            if run(step, root).returncode:
                raise ReleaseError(f"`{shlex.join(step)}` failed")
    except (ReleaseError, OSError) as error:
        raise ReleaseError(f"{error}\nTo undo the release, run:\n{restore}") from error

    tag_default = f'claude plugin tag {rel} -m "{plugin} %s"'
    try:
        tagged = run_configured("RELEASE_TAG_CMD", tag_default, root).returncode == 0
    except OSError:
        tagged = False
    if not tagged:
        rerun = os.environ.get("RELEASE_TAG_CMD") or tag_default
        raise ReleaseError(f"the release commit is complete but the tag command failed. Rerun it from {root}:\n{rerun}")
    print(f"released {plugin} {version}: one commit and tag {plugin}--v{version}; nothing was pushed")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plugin", default="")
    parser.add_argument("--version", default="")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args(argv)
    try:
        release(args.root.resolve(), args.plugin, args.version)
    except (ReleaseError, ValueError) as error:
        print(f"refusing: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
