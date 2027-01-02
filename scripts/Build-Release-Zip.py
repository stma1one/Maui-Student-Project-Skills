#!/usr/bin/env python3
"""Build a clean student/teacher release ZIP, SHA-256 checksum, and extracted CHANGELOG notes.

Excludes internal/instructor-only artifacts per PACKAGE-MANIFEST.md:
- .git/, dist/, __pycache__/, *.pyc
- any evals/ directory
- Set-Maui-Agent-Mode.* instructor mode-switch scripts

Usage:
    python3 scripts/Build-Release-Zip.py
    python3 scripts/Build-Release-Zip.py --output-dir dist
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
import zipfile
from pathlib import Path

CHANGELOG_HEADING_RE = re.compile(r"^## \[(\d+\.\d+\.\d+)\](?:\s*-\s*\d{4}-\d{2}-\d{2})?\s*$", re.MULTILINE)
EXCLUDED_DIRS = {".git", "dist", "__pycache__", ".venv", "venv", "evals", "tests"}
EXCLUDED_FILENAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".zip"}


def should_exclude(rel_path: Path) -> bool:
    parts = rel_path.parts
    if any(part in EXCLUDED_DIRS for part in parts):
        return True
    name = rel_path.name
    if name in EXCLUDED_FILENAMES:
        return True
    if rel_path.suffix.lower() in EXCLUDED_SUFFIXES:
        return True
    if name.startswith("Set-Maui-Agent-Mode."):
        return True
    return False


def extract_changelog_section(changelog_path: Path, version: str) -> str:
    content = changelog_path.read_text(encoding="utf-8-sig")
    matches = list(CHANGELOG_HEADING_RE.finditer(content))
    for idx, match in enumerate(matches):
        if match.group(1) == version:
            start = match.start()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(content)
            section = content[start:end].strip()
            # Strip trailing horizontal rule if present
            section = re.sub(r"\n---\s*$", "", section).strip()
            return section + "\n"
    raise ValueError(f"Version [{version}] not found in {changelog_path}")


def build_release(root: Path, output_dir: Path, version_override: str | None = None) -> tuple[Path, Path, Path, int]:
    version = (version_override or (root / "VERSION").read_text(encoding="utf-8-sig")).strip()
    if not re.match(r"^\d+\.\d+\.\d+$", version):
        raise ValueError(f"Invalid SemVer version: {version!r}")

    output_dir.mkdir(parents=True, exist_ok=True)
    archive_stem = f"maui-k12-baton-workflow-v{version}"
    zip_path = output_dir / f"{archive_stem}.zip"
    sha_path = output_dir / f"{archive_stem}.zip.sha256"
    notes_path = output_dir / f"release-notes-v{version}.md"

    files_to_pack: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if should_exclude(rel):
            continue
        files_to_pack.append(rel)

    with zipfile.ZipFile(zip_path, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for rel in files_to_pack:
            arcname = f"{archive_stem}/{rel.as_posix()}"
            zf.write(root / rel, arcname=arcname)

    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    sha_path.write_text(f"{digest}  {zip_path.name}\n", encoding="utf-8")

    notes = extract_changelog_section(root / "CHANGELOG.md", version)
    notes_path.write_text(notes, encoding="utf-8")

    return zip_path, sha_path, notes_path, len(files_to_pack)


def build_standalone_companion_release(
    root: Path, output_dir: Path, version_override: str | None = None
) -> tuple[Path, Path, int]:
    """Build a standalone ZIP + SHA-256 for companion-skills/maui-step-guide-author/."""
    version = (version_override or (root / "VERSION").read_text(encoding="utf-8-sig")).strip()
    if not re.match(r"^\d+\.\d+\.\d+$", version):
        raise ValueError(f"Invalid SemVer version: {version!r}")

    companion_root = root / "companion-skills" / "maui-step-guide-author"
    if not companion_root.is_dir():
        raise FileNotFoundError(f"Missing standalone companion directory: {companion_root}")

    output_dir.mkdir(parents=True, exist_ok=True)
    archive_stem = f"maui-step-guide-author-v{version}"
    zip_path = output_dir / f"{archive_stem}.zip"
    sha_path = output_dir / f"{archive_stem}.zip.sha256"

    files_to_pack: list[Path] = []
    for path in sorted(companion_root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(companion_root)
        if should_exclude(rel):
            continue
        files_to_pack.append(rel)

    with zipfile.ZipFile(zip_path, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for rel in files_to_pack:
            arcname = f"{archive_stem}/{rel.as_posix()}"
            zf.write(companion_root / rel, arcname=arcname)

    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    sha_path.write_text(f"{digest}  {zip_path.name}\n", encoding="utf-8")
    return zip_path, sha_path, len(files_to_pack)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build release ZIPs (main + standalone companion), SHA-256 checksums, and CHANGELOG notes.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent, help="Repository root path.")
    parser.add_argument("--output-dir", type=Path, default=None, help="Output directory (default: <root>/dist).")
    parser.add_argument("--version", type=str, default=None, help="Optional version override.")
    args = parser.parse_args()

    root = args.root.resolve()
    out_dir = (args.output_dir or (root / "dist")).resolve()

    zip_path, sha_path, notes_path, file_count = build_release(root, out_dir, version_override=args.version)
    comp_zip, comp_sha, comp_count = build_standalone_companion_release(root, out_dir, version_override=args.version)
    sha_line = sha_path.read_text(encoding="utf-8").strip()
    comp_sha_line = comp_sha.read_text(encoding="utf-8").strip()
    print(f"[OK] Built release archive: {zip_path} ({file_count} files)")
    print(f"[OK] SHA-256: {sha_line}")
    print(f"[OK] Built standalone companion archive: {comp_zip} ({comp_count} files)")
    print(f"[OK] Standalone SHA-256: {comp_sha_line}")
    print(f"[OK] Release notes: {notes_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
