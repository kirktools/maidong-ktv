#!/usr/bin/env python3
"""Generate expanded Markdown release notes from git commits since the previous tag."""
from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys
import urllib.parse
from typing import NamedTuple

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_REPO = "kirktools/maidong-ktv"

SECTIONS = [
    ("feat", "✨ 新功能"),
    ("fix", "🐛 问题修复"),
    ("perf", "⚡ 性能优化"),
    ("refactor", "♻️ 重构与整理"),
    ("build", "🛠️ 工程与自动化"),
    ("ci", "🛠️ 工程与自动化"),
    ("chore", "🛠️ 工程与自动化"),
    ("test", "✅ 测试"),
    ("docs", "📝 文档更新"),
    ("other", "📦 其他变更"),
]

PREFIX_RE = re.compile(r"^([a-zA-Z]+)(?:\([^)]*\))?!?:\s*(.+)$")
RELEASE_COMMIT_RE = re.compile(r"^release:\s*v?[0-9]+\.[0-9]+\.[0-9]+", re.IGNORECASE)
GLOB_META_RE = re.compile(r"([\\*?\[])")


class Commit(NamedTuple):
    full_sha: str
    short_sha: str
    subject: str


def git(args: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(ROOT), *args],
        capture_output=True,
        text=True,
        check=check,
    )


def resolve_commit(ref: str) -> str:
    res = git(["rev-parse", "--verify", f"{ref}^{{commit}}"], check=False)
    if res.returncode != 0 or not res.stdout.strip():
        detail = res.stderr.strip() or f"invalid git ref: {ref}"
        raise RuntimeError(detail)
    return res.stdout.strip()


def escape_glob(pattern: str) -> str:
    return GLOB_META_RE.sub(r"\\\1", pattern)


def escape_markdown_text(text: str) -> str:
    parts = text.split("`")
    for idx in range(0, len(parts), 2):
        parts[idx] = parts[idx].replace("<", "&lt;").replace(">", "&gt;")
    return "`".join(parts)


def find_previous_tag(target_sha: str, exclude_tag: str = "") -> str | None:
    excludes: list[str] = []
    if exclude_tag:
        excludes.append(exclude_tag)
        tag_commit = git(["rev-parse", "-q", "--verify", f"refs/tags/{exclude_tag}^{{commit}}"], check=False)
        if tag_commit.returncode == 0 and tag_commit.stdout.strip():
            points = git(["tag", "--points-at", tag_commit.stdout.strip()], check=False)
            for name in points.stdout.splitlines():
                name = name.strip()
                if name and name not in excludes:
                    excludes.append(name)

    cmd = [
        "describe",
        "--tags",
        "--abbrev=0",
        "--match",
        "v[0-9]*",
        "--match",
        "[0-9]*",
    ]
    for name in excludes:
        cmd.extend(["--exclude", escape_glob(name)])
    cmd.append(target_sha)

    res = git(cmd, check=False)
    tag = res.stdout.strip()
    return tag if res.returncode == 0 and tag else None


def collect_commits(prev_tag: str | None, target_sha: str) -> list[Commit]:
    rev_range = f"{prev_tag}..{target_sha}" if prev_tag else target_sha
    res = git(["log", "--no-merges", "--format=%H%x1f%h%x1f%s", rev_range, "--"])
    commits: list[Commit] = []
    for line in res.stdout.splitlines():
        if not line.strip():
            continue
        parts = line.split("\x1f", 2)
        if len(parts) != 3:
            continue
        full_sha, short_sha, subject = parts[0], parts[1], parts[2].strip()
        if RELEASE_COMMIT_RE.match(subject):
            continue
        commits.append(Commit(full_sha, short_sha, subject))
    return commits


def render_notes(
    tag: str,
    target_sha: str,
    prev_tag: str | None,
    repo: str,
) -> str:
    commits = collect_commits(prev_tag, target_sha)
    grouped: dict[str, list[str]] = {}
    type_to_title = dict(SECTIONS)
    ordered_titles: list[str] = []
    for _, title in SECTIONS:
        if title not in ordered_titles:
            ordered_titles.append(title)

    for commit in commits:
        match = PREFIX_RE.match(commit.subject)
        if match:
            kind = match.group(1).lower()
            text = match.group(2).strip()
            title = type_to_title.get(kind, type_to_title["other"])
        else:
            text = commit.subject
            title = type_to_title["other"]
        safe_text = escape_markdown_text(text)
        link = f"[`{commit.short_sha}`](https://github.com/{repo}/commit/{commit.full_sha})"
        grouped.setdefault(title, []).append(f"- {safe_text} ({link})")

    lines: list[str] = ["## 本次更新内容", ""]
    if grouped:
        for title in ordered_titles:
            items = grouped.get(title)
            if not items:
                continue
            lines.append(f"### {title}")
            lines.extend(items)
            lines.append("")
    else:
        lines.append("- 例行维护与构建更新")
        lines.append("")

    lines.extend([
        "## 安装与升级提示",
        "",
        "- **首次从原上游版本（yangyachao-X）切换至本仓库正式版**：因签名证书不同，Android 系统会提示签名冲突，请**先卸载旧版再安装本 APK**（`/sdcard/MaidongKTV` 下已下载的歌曲和缓存不受影响，重新登录 i歌霸账号即可）。",
        "- **本仓库后续版本**：可直接在应用内检测到更新并覆盖安装，无需卸载。",
        "",
    ])

    if prev_tag:
        prev_q = urllib.parse.quote(prev_tag, safe="")
        tag_q = urllib.parse.quote(tag, safe="")
        lines.append(
            f"**完整变更对比**：[{prev_tag}...{tag}](https://github.com/{repo}/compare/{prev_q}...{tag_q})"
        )
    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate expanded GitHub Release notes.")
    parser.add_argument("--tag", required=True, help="Release tag name (e.g. v3.1.0)")
    parser.add_argument("--ref", default="", help="Git ref to collect commits up to (defaults to --tag if it exists, else HEAD)")
    parser.add_argument("--prev-tag", default="", help="Previous tag to diff from (auto-detected if omitted)")
    parser.add_argument("--repo", default=DEFAULT_REPO, help="GitHub owner/repo")
    parser.add_argument("--output", default="", help="Write output to file instead of stdout")
    args = parser.parse_args()

    ref = args.ref
    if not ref:
        exists = git(["rev-parse", "-q", "--verify", f"refs/tags/{args.tag}"], check=False).returncode == 0
        ref = args.tag if exists else "HEAD"

    try:
        target_sha = resolve_commit(ref)
        prev_tag = args.prev_tag or find_previous_tag(target_sha, exclude_tag=args.tag)
        if args.prev_tag:
            resolve_commit(args.prev_tag)
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    notes = render_notes(tag=args.tag, target_sha=target_sha, prev_tag=prev_tag, repo=args.repo)

    if args.output:
        output_path = pathlib.Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(notes, encoding="utf-8")
    else:
        sys.stdout.write(notes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
