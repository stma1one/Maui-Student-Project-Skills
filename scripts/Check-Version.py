#!/usr/bin/env python3
"""Verify that VERSION is the single source of truth across the entire package.

Usage:
    python3 scripts/Check-Version.py
    python3 scripts/Check-Version.py --tag v1.6.0
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
CHANGELOG_HEADING_RE = re.compile(r"^## \[(\d+\.\d+\.\d+)\](?:\s*-\s*\d{4}-\d{2}-\d{2})?\s*$", re.MULTILINE)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def check_version(root: Path, expected_tag: str | None = None) -> list[str]:
    errors: list[str] = []

    version_file = root / "VERSION"
    if not version_file.is_file():
        return [f"Missing root VERSION file: {version_file}"]

    version = read_text(version_file).strip()
    if not SEMVER_RE.match(version):
        return [f"Invalid SemVer in VERSION: {version!r} (expected X.Y.Z)"]

    if expected_tag is not None:
        normalized_tag = expected_tag.strip()
        if normalized_tag.startswith("refs/tags/"):
            normalized_tag = normalized_tag[len("refs/tags/"):]
        if normalized_tag != f"v{version}":
            errors.append(
                f"Git tag mismatch: tag is {normalized_tag!r}, but VERSION is {version!r} (expected 'v{version}')."
            )

    checks: list[tuple[str, list[str]]] = [
        (
            "PACKAGE-MANIFEST.md",
            [
                f"Version: {version}",
                f"maui-step-guide-author (v{version})",
            ],
        ),
        (
            "companion-skills/maui-step-guide-author/PACKAGE-MANIFEST.md",
            [
                f"Version: {version}",
                f"Parent Package: MAUI K12 Baton Workflow Skill (v{version})",
            ],
        ),
        (
            "README.md",
            [f"(v{version})"],
        ),
        (
            "CITATION.cff",
            [f"version: {version}"],
        ),
        (
            "AGENTS.md",
            [f"(v{version})"],
        ),
        (
            "CLAUDE.md",
            [f"(v{version})"],
        ),
        (
            "project-template/AGENTS.md",
            [f"(v{version})"],
        ),
    ]

    for rel_path, needles in checks:
        file_path = root / rel_path
        if not file_path.is_file():
            errors.append(f"Missing versioned file: {rel_path}")
            continue
        content = read_text(file_path)
        for needle in needles:
            if needle not in content:
                errors.append(f"{rel_path}: expected to contain {needle!r}")

    changelog_path = root / "CHANGELOG.md"
    if not changelog_path.is_file():
        errors.append("Missing CHANGELOG.md")
    else:
        changelog = read_text(changelog_path)
        matches = list(CHANGELOG_HEADING_RE.finditer(changelog))
        if not matches:
            errors.append("CHANGELOG.md: no '## [X.Y.Z]' release headings found.")
        else:
            top_version = matches[0].group(1)
            if top_version != version:
                errors.append(
                    f"CHANGELOG.md: top release heading is [{top_version}], expected [{version}]."
                )
            for idx, match in enumerate(matches):
                sec_version = match.group(1)
                start = match.end()
                end = matches[idx + 1].start() if idx + 1 < len(matches) else len(changelog)
                section_body = changelog[start:end]
                if "### Teacher Upgrade Action" not in section_body:
                    errors.append(
                        f"CHANGELOG.md: release [{sec_version}] is missing a '### Teacher Upgrade Action' section."
                    )

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate single-source VERSION consistency across the repository.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent, help="Repository root path.")
    parser.add_argument("--tag", type=str, default=None, help="Optional git tag (e.g. v1.6.0) to verify against VERSION.")
    args = parser.parse_args()

    errors = check_version(args.root.resolve(), expected_tag=args.tag)
    if errors:
        print("[FAIL] Version consistency check failed:")
        for err in errors:
            print(f"  - {err}")
        return 1

    version = read_text(args.root.resolve() / "VERSION").strip()
    tag_note = f" (tag {args.tag})" if args.tag else ""
    print(f"[OK] Version {version}{tag_note} is synchronized across VERSION, manifests, docs, and CHANGELOG.md.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
