#!/usr/bin/env python3
"""Release helper with dry-run support for maidong-ktv.

Updates versionCode/versionName in app/build.gradle, commits, tags vX.Y.Z,
and pushes to origin to trigger the GitHub Actions Release workflow.
"""
from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
APP_GRADLE = ROOT / "app/build.gradle"
VERSION_CODE_RE = re.compile(r"(versionCode\s+)(\d+)")
VERSION_NAME_RE = re.compile(r'(versionName\s+")([0-9]+\.[0-9]+\.[0-9]+)(")')


def run(cmd: list[str], capture: bool = False, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=ROOT, capture_output=capture, text=True, check=check)


def read_versions() -> tuple[int, str]:
    text = APP_GRADLE.read_text(encoding="utf-8")
    code_match = VERSION_CODE_RE.search(text)
    name_match = VERSION_NAME_RE.search(text)
    if not code_match or not name_match:
        raise RuntimeError("Could not parse versionCode/versionName from app/build.gradle")
    return int(code_match.group(2)), name_match.group(2)


def parse_semver(value: str) -> tuple[int, int, int]:
    if not re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", value):
        raise ValueError(f"Invalid semantic version (no leading zeros): {value}")
    major, minor, patch = (int(part) for part in value.split("."))
    return major, minor, patch


def bump_version(current: str, bump: str) -> str:
    cur_tuple = parse_semver(current)
    major, minor, patch = cur_tuple
    if bump == "major":
        return f"{major + 1}.0.0"
    if bump == "minor":
        return f"{major}.{minor + 1}.0"
    if bump == "patch":
        return f"{major}.{minor}.{patch + 1}"
    next_tuple = parse_semver(bump)
    if next_tuple <= cur_tuple:
        raise ValueError(f"Target version {bump} must be strictly greater than current version {current}")
    return bump


def recent_commits() -> list[str]:
    last_tag = run(["git", "describe", "--tags", "--abbrev=0"], capture=True, check=False)
    rev_range = f"{last_tag.stdout.strip()}..HEAD" if last_tag.returncode == 0 and last_tag.stdout.strip() else "HEAD~10..HEAD"
    log = run(["git", "log", "--oneline", rev_range], capture=True, check=False)
    return [line for line in log.stdout.splitlines() if line.strip()]


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare or publish a maidong-ktv GitHub Release.")
    parser.add_argument("--bump", default="patch", help="patch | minor | major | X.Y.Z")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without modifying git or files")
    parser.add_argument("--remote", default="origin", help="Git remote to push tag and branch to")
    args = parser.parse_args()

    current_code, current_name = read_versions()
    next_code = current_code + 1
    next_name = bump_version(current_name, args.bump)
    tag = f"v{next_name}"

    branch = run(["git", "rev-parse", "--abbrev-ref", "HEAD"], capture=True).stdout.strip()
    status = run(["git", "status", "--porcelain"], capture=True).stdout.strip()
    local_tag_exists = (
        run(["git", "rev-parse", "-q", "--verify", f"refs/tags/{tag}"], capture=True, check=False).returncode == 0
        or run(["git", "rev-parse", "-q", "--verify", f"refs/tags/{next_name}"], capture=True, check=False).returncode == 0
    )

    print("=== Maidong KTV Release Plan ===")
    print(f"Branch:       {branch}")
    print(f"Version:      {current_name} (code {current_code}) -> {next_name} (code {next_code})")
    print(f"Tag:          {tag}")
    print(f"Remote:       {args.remote}")
    print(f"Working tree: {'clean' if not status else 'DIRTY'}")
    print("Release notes preview:")
    preview = run(
        [sys.executable, "scripts/generate-release-notes.py", "--tag", tag, "--ref", "HEAD"],
        capture=True,
        check=False,
    )
    if preview.returncode == 0 and preview.stdout.strip():
        for line in preview.stdout.splitlines():
            print(f"  {line}")
    else:
        if preview.returncode != 0 and preview.stderr.strip():
            print(f"  [warning] release notes preview failed: {preview.stderr.strip()}", file=sys.stderr)
        commits = recent_commits()
        if commits:
            for line in commits[:20]:
                print(f"  - {line}")
        else:
            print("  (none)")

    if args.dry_run:
        if local_tag_exists:
            print(f"\n[DRY-RUN WARNING] Tag {tag} (or {next_name}) already exists locally.", file=sys.stderr)
            return 1
        print("\n[DRY-RUN] No files were modified and nothing was committed or pushed.")
        return 0

    if branch not in ("master", "main"):
        print(f"Refusing to release from non-default branch '{branch}'.", file=sys.stderr)
        return 1
    if status:
        print("Working tree has uncommitted changes. Commit or stash them before releasing.", file=sys.stderr)
        return 1
    if local_tag_exists:
        print(f"Tag {tag} (or {next_name}) already exists locally.", file=sys.stderr)
        return 1
    remote_tag = run(
        ["git", "ls-remote", "--tags", args.remote, f"refs/tags/{tag}", f"refs/tags/{next_name}"],
        capture=True,
        check=False,
    )
    if remote_tag.returncode != 0:
        print(f"Failed to query remote '{args.remote}': {remote_tag.stderr.strip()}", file=sys.stderr)
        return 1
    if remote_tag.stdout.strip():
        print(f"Tag {tag} (or {next_name}) already exists on remote '{args.remote}'.", file=sys.stderr)
        return 1

    print("\nRunning pre-release checks (make check)...")
    run(["make", "check"])

    answer = input(f"\nProceed to bump to {next_name} (code {next_code}), commit, tag {tag}, and push to {args.remote}? [y/N] ").strip().lower()
    if answer not in ("y", "yes"):
        print("Release aborted.")
        return 1

    text = APP_GRADLE.read_text(encoding="utf-8")
    updated = VERSION_CODE_RE.sub(rf"\g<1>{next_code}", text, count=1)
    updated = VERSION_NAME_RE.sub(rf"\g<1>{next_name}\g<3>", updated, count=1)
    APP_GRADLE.write_text(updated, encoding="utf-8")

    run(["git", "add", "app/build.gradle"])
    run(["git", "commit", "-m", f"release: {tag}"])
    run(["git", "tag", "-a", tag, "-m", f"Release {tag}"])
    run(["git", "push", "--atomic", args.remote, branch, tag])

    print(f"\nPushed {branch} and tag {tag} to {args.remote}. GitHub Actions will build and publish the Release.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
