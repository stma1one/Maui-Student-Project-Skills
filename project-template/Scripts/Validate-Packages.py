#!/usr/bin/env python3
"""
Validate-Packages.py
--------------------
Checks NuGet PackageReference / PackageVersion entries in every .csproj (and
Directory.Packages.props) against the K12 approved-stack policy:

- Approved local SQLite stacks:
  * sqlite-net-pcl (optionally with SQLiteNetExtensions / SQLiteNetExtensions.Async)
  * Microsoft.Data.Sqlite (official Microsoft ADO.NET SQLite provider)
- Denied data-access packages (EF Core, Dapper, LiteDB, System.Data.SQLite,
  Realm, MongoDB drivers, NHibernate, ServiceStack.OrmLite, linq2db) fail the check.
- CommunityToolkit.Mvvm is permitted ONLY when WeakReferenceMessenger is used
  in project .cs files (per Vanilla C# MVVM policy); otherwise it fails the check.
  CommunityToolkit.Maui (UI controls) remains always allowed.

This is a static declaration check: it reads project files (and scans for
WeakReferenceMessenger when CommunityToolkit.Mvvm is present) and does not
prove runtime behavior.

Exit codes: 0 = PASS, 1 = denied package found, 2 = no project file.
"""

from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

# (regex over package id, reason, replacement)
DENIED = [
    (r"^Microsoft\.EntityFrameworkCore(\..*)?$", "EF Core is not the approved K12 data stack",
     "Use sqlite-net-pcl (SQLiteAsyncConnection, with SQLiteNetExtensions only for relationships) or Microsoft.Data.Sqlite"),
    (r"^Dapper(\..*)?$", "Dapper is not the approved K12 data stack",
     "Use sqlite-net-pcl (SQLiteAsyncConnection) or Microsoft.Data.Sqlite"),
    (r"^LiteDB(\..*)?$", "LiteDB is not the approved K12 data stack",
     "Use sqlite-net-pcl (SQLiteAsyncConnection) or Microsoft.Data.Sqlite"),
    (r"^System\.Data\.SQLite(\..*)?$", "System.Data.SQLite is not the approved K12 data stack",
     "Use sqlite-net-pcl (SQLiteAsyncConnection) or Microsoft.Data.Sqlite"),
    (r"^Realm(\..*)?$", "Realm is not the approved K12 data stack",
     "Use sqlite-net-pcl (SQLiteAsyncConnection) or Microsoft.Data.Sqlite"),
    (r"^MongoDB\..*$", "MongoDB drivers are not the approved K12 data stack",
     "Use sqlite-net-pcl / Microsoft.Data.Sqlite locally, or an approved remote-sync route from the rubric"),
    (r"^NHibernate(\..*)?$", "NHibernate is not the approved K12 data stack",
     "Use sqlite-net-pcl (SQLiteAsyncConnection) or Microsoft.Data.Sqlite"),
    (r"^ServiceStack\.OrmLite(\..*)?$", "ServiceStack.OrmLite is not the approved K12 data stack",
     "Use sqlite-net-pcl (SQLiteAsyncConnection) or Microsoft.Data.Sqlite"),
    (r"^linq2db(\..*)?$", "linq2db is not the approved K12 data stack",
     "Use sqlite-net-pcl (SQLiteAsyncConnection) or Microsoft.Data.Sqlite"),
]

EXCLUDED_DIRS = {".git", ".vs", "bin", "obj", "Scripts", ".agents"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate NuGet packages against the K12 approved-stack policy.")
    parser.add_argument("--project-root", default=str(Path(__file__).resolve().parent.parent),
                        help="Project root path")
    return parser.parse_args()


def package_ids(project_file: Path) -> list[str]:
    """PackageReference Include values; falls back to regex if XML is malformed."""
    text = project_file.read_text(encoding="utf-8", errors="ignore")
    ids: list[str] = []
    try:
        root = ET.fromstring(text)
        for elem in root.iter():
            if elem.tag.split("}")[-1] in ("PackageReference", "PackageVersion"):
                include = elem.attrib.get("Include") or elem.attrib.get("Update")
                if include:
                    ids.append(include.strip())
    except ET.ParseError:
        ids = re.findall(r'<Package(?:Reference|Version)\s+[^>]*Include="([^"]+)"', text)
    return ids


def project_uses_weak_reference_messenger(project_root: Path) -> bool:
    for cs_file in project_root.rglob("*.cs"):
        if not cs_file.is_file():
            continue
        if any(part in EXCLUDED_DIRS for part in cs_file.relative_to(project_root).parts):
            continue
        text = cs_file.read_text(encoding="utf-8", errors="ignore")
        if "WeakReferenceMessenger" in text:
            return True
    return False


def main() -> int:
    args = parse_args()
    project_root = Path(args.project_root).resolve()

    project_files = [
        p for p in sorted(project_root.rglob("*"))
        if p.is_file()
        and (p.suffix.lower() == ".csproj" or p.name == "Directory.Packages.props")
        and not any(part in EXCLUDED_DIRS for part in p.relative_to(project_root).parts)
    ]
    if not project_files:
        print(f"ERROR: No .csproj / Directory.Packages.props found under {project_root}", file=sys.stderr)
        return 2

    print("Checking NuGet packages against the K12 approved-stack policy...")
    found = 0
    checked = 0
    uses_messenger: bool | None = None

    for project_file in project_files:
        for pkg in package_ids(project_file):
            checked += 1
            if re.match(r"^CommunityToolkit\.Mvvm$", pkg, re.IGNORECASE):
                if uses_messenger is None:
                    uses_messenger = project_uses_weak_reference_messenger(project_root)
                if uses_messenger:
                    rel = project_file.relative_to(project_root)
                    print(f"[OK] {pkg} -> {rel} (permitted for WeakReferenceMessenger; MVVM source generators remain disallowed)")
                    continue
                found += 1
                rel = project_file.relative_to(project_root)
                print(f"\033[0;33m[DENIED PACKAGE] {pkg} -> {rel}\033[0m")
                print("  Reason:      CommunityToolkit.Mvvm is disallowed for MVVM source generators (and no WeakReferenceMessenger usage was found)")
                print("  Replacement: Use explicit Vanilla C# INotifyPropertyChanged properties and ICommand/Command (CommunityToolkit.Maui UI controls and WeakReferenceMessenger stay allowed)")
                continue

            for pattern, reason, replacement in DENIED:
                if re.match(pattern, pkg, re.IGNORECASE):
                    found += 1
                    rel = project_file.relative_to(project_root)
                    print(f"\033[0;33m[DENIED PACKAGE] {pkg} -> {rel}\033[0m")
                    print(f"  Reason:      {reason}")
                    print(f"  Replacement: {replacement}")
                    break

    print(f"Checked {checked} package reference(s) in {len(project_files)} project file(s).")
    if found:
        print("\033[0;33mRESULT: CHECK REQUIRED\033[0m")
        return 1
    print("\033[0;32mRESULT: PASS\033[0m")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
