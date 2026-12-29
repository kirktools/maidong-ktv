#!/usr/bin/env python3
"""Public repository privacy and hygiene check (Python 3 stdlib only)."""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

FORBIDDEN_FILENAMES = (
    re.compile(r"(^|/)WX_resized\.(jpg|jpeg|png)$", re.IGNORECASE),
    re.compile(r"\.(jks|keystore|p12|pem|key)$", re.IGNORECASE),
    re.compile(r"(^|/)local\.properties$"),
    re.compile(r"(^|/)\.env(\.|$)"),
)

TEXT_SUFFIXES = {
    ".kt", ".java", ".xml", ".gradle", ".properties", ".md", ".txt", ".json",
    ".js", ".cjs", ".mjs", ".css", ".html", ".yml", ".yaml", ".py", ".sh",
    ".ps1", ".mk", ".cpp", ".h", ".c", ".pro",
}

CONTENT_RULES = [
    ("local macOS home path", re.compile(r"/Users/[A-Za-z0-9._-]+/")),
    ("local Windows home path", re.compile(r"C:\\{1,2}Users\\{1,2}[A-Za-z0-9._-]+\\{1,2}", re.IGNORECASE)),
    ("private key block", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("GitHub personal token", re.compile(r"\b(ghp|gho|ghu|ghs|github_pat)_[A-Za-z0-9_]{20,}\b")),
    ("hardcoded keystore password", re.compile(r'''(storePassword|keyPassword)\s+["'][^"']+["']''')),
]

SKIP_PREFIXES = (
    "third_party/",
    "app/src/main/assets/ffmpeg-licenses/",
)

SKIP_FILES = {
    "scripts/check-public-content.py",
}


def tracked_and_untracked_files() -> list[str]:
    result = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        check=True,
        capture_output=True,
        text=True,
    )
    return [entry for entry in result.stdout.split("\0") if entry]


def main() -> int:
    errors: list[str] = []

    license_path = ROOT / "LICENSE"
    if not license_path.is_file() or license_path.stat().st_size < 100:
        errors.append("Missing or empty LICENSE file at repository root.")

    gradle_file = ROOT / "app/build.gradle"
    gradle_text = gradle_file.read_text(encoding="utf-8")
    if not re.search(r"versionCode\s+\d+", gradle_text):
        errors.append("app/build.gradle is missing a valid versionCode.")
    if not re.search(r'versionName\s+"[0-9]+\.[0-9]+\.[0-9]+[^"]*"', gradle_text):
        errors.append("app/build.gradle is missing a valid semver versionName.")

    files = tracked_and_untracked_files()
    for rel in files:
        if any(p.search(rel) for p in FORBIDDEN_FILENAMES):
            errors.append(f"Forbidden file in repository: {rel}")
            continue
        if rel in SKIP_FILES or rel.startswith(SKIP_PREFIXES):
            continue
        path = ROOT / rel
        if not path.is_file():
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES and path.name != "Makefile":
            continue
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError as exc:
            errors.append(f"Unable to read {rel}: {exc}")
            continue
        for lineno, line in enumerate(content.splitlines(), start=1):
            for label, pattern in CONTENT_RULES:
                if pattern.search(line):
                    errors.append(f"{rel}:{lineno}: detected {label}")

    if errors:
        print("Public content check FAILED:", file=sys.stderr)
        for item in errors:
            print(f"  - {item}", file=sys.stderr)
        return 1

    print(f"Public content check PASSED ({len(files)} files scanned).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
