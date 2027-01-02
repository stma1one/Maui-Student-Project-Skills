#!/usr/bin/env python3
"""End-to-end non-destructive upgrade regression test for MAUI K12 Baton Workflow.

Verifies that running Install-Skill.ps1 (-Upgrade) or Install-Skill.sh (--upgrade)
against an existing student project:
  1. Preserves all student edits in Learning/*.md.
  2. Preserves .agents/MAUI-Agent-Mode.json values.
  3. Never overwrites a modified AGENTS.md and writes the updated template to AGENTS.md.new.
  4. Deletes stale files inside .agents/skills/* and syncs skills cleanly from the repo.
  5. Performs zero writes to the repository directory itself.

Uses Python standard library only (zero external dependencies).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

IGNORED_COPY_NAMES = {".git", "dist", "__pycache__", ".venv", "venv"}
STUDENT_AGENTS_LINE = "# STUDENT_CUSTOM_AGENTS_MARKER_DO_NOT_OVERWRITE"
TEMPLATE_UPGRADE_LINE = "<!-- UPGRADE_TEMPLATE_CHANGE_MARKER_V_TEST -->"


def sha256_bytes(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot_directory(root: Path) -> dict[str, tuple[int, int]]:
    """Return a map of relative POSIX path -> (size, mtime_ns) excluding VCS/build noise."""
    snap: dict[str, tuple[int, int]] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in IGNORED_COPY_NAMES]
        for fname in filenames:
            if fname.endswith(".pyc") or fname.endswith(".pyo"):
                continue
            full = Path(dirpath) / fname
            rel = full.relative_to(root).as_posix()
            st = full.stat()
            snap[rel] = (st.st_size, st.st_mtime_ns)
    return snap


def collect_skill_hashes(skill_dir: Path, exclude_evals: bool = False) -> dict[str, str]:
    """Collect relative POSIX path -> SHA-256 for all files in a skill directory."""
    result: dict[str, str] = {}
    for p in sorted(skill_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(skill_dir)
        if exclude_evals and "evals" in rel.parts:
            continue
        if "__pycache__" in rel.parts or p.suffix in {".pyc", ".pyo"}:
            continue
        result[rel.as_posix()] = sha256_bytes(p)
    return result


def create_fake_maui_project(project_dir: Path) -> None:
    """Create a minimal fake .NET MAUI project without invoking `dotnet new maui`."""
    project_dir.mkdir(parents=True, exist_ok=True)

    csproj_content = (
        '<Project Sdk="Microsoft.NET.Sdk">\n'
        "  <PropertyGroup>\n"
        "    <TargetFramework>net10.0</TargetFramework>\n"
        "    <UseMaui>true</UseMaui>\n"
        "    <OutputType>Exe</OutputType>\n"
        "    <RootNamespace>FakeMauiApp</RootNamespace>\n"
        "  </PropertyGroup>\n"
        "</Project>\n"
    )
    (project_dir / "FakeMauiApp.csproj").write_text(csproj_content, encoding="utf-8")

    maui_program_content = (
        "namespace FakeMauiApp;\n\n"
        "public static class MauiProgram\n"
        "{\n"
        "    public static object CreateMauiApp()\n"
        "    {\n"
        "        return new object();\n"
        "    }\n"
        "}\n"
    )
    (project_dir / "MauiProgram.cs").write_text(maui_program_content, encoding="utf-8")

    sln_content = (
        "Microsoft Visual Studio Solution File, Format Version 12.00\n"
        "# Visual Studio Version 17\n"
        'Project("{FAE04EC0-301F-11D3-BF4B-00C04F79EFBC}") = "FakeMauiApp", "FakeMauiApp.csproj", "{11111111-1111-1111-1111-111111111111}"\n'
        "EndProject\n"
        "Global\n"
        "EndGlobal\n"
    )
    (project_dir / "FakeMauiApp.sln").write_text(sln_content, encoding="utf-8")


def copy_repo_to_temp(repo_root: Path, dest: Path) -> None:
    def ignore_fn(_src: str, names: list[str]) -> set[str]:
        ignored = {n for n in names if n in IGNORED_COPY_NAMES or n.endswith((".pyc", ".pyo"))}
        return ignored

    shutil.copytree(repo_root, dest, ignore=ignore_fn)


def run_installer(repo_copy: Path, project_dir: Path, installer_kind: str, upgrade: bool) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    # Prevent Ensure-Test-Project from making NuGet HTTP calls during offline CI tests
    env["MAUI_SKIP_TESTS"] = "1"
    env["MAUI_NO_PYTHON_INSTALL"] = "1"

    if installer_kind == "ps1":
        pwsh = shutil.which("powershell.exe") or shutil.which("pwsh")
        if not pwsh:
            raise RuntimeError("Neither powershell.exe nor pwsh was found on PATH.")
        cmd = [
            pwsh,
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(repo_copy / "scripts" / "Install-Skill.ps1"),
            "-Target",
            "Project",
            "-ProjectPath",
            str(project_dir),
            "-SkipDevFlow",
            "-SkipCli",
        ]
        if upgrade:
            cmd.append("-Upgrade")
    elif installer_kind == "sh":
        bash = shutil.which("bash")
        if not bash:
            raise RuntimeError("bash was not found on PATH.")
        cmd = [
            bash,
            str(repo_copy / "scripts" / "Install-Skill.sh"),
            "Project",
            str(project_dir),
            "--skip-devflow",
            "--skip-cli",
        ]
        if upgrade:
            cmd.append("--upgrade")
    else:
        raise ValueError(f"Unsupported installer kind: {installer_kind}")

    return subprocess.run(cmd, capture_output=True, text=True, env=env)


def run_standalone_companion_installer(
    repo_copy: Path, project_dir: Path, installer_kind: str, upgrade: bool
) -> subprocess.CompletedProcess[str]:
    comp_root = repo_copy / "companion-skills" / "maui-step-guide-author"
    if installer_kind == "ps1":
        pwsh = shutil.which("powershell.exe") or shutil.which("pwsh")
        if not pwsh:
            raise RuntimeError("Neither powershell.exe nor pwsh was found on PATH.")
        cmd = [
            pwsh,
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(comp_root / "Install-Skill.ps1"),
            "-Target",
            "Project",
            "-ProjectPath",
            str(project_dir),
        ]
        if upgrade:
            cmd.append("-Upgrade")
    elif installer_kind == "sh":
        bash = shutil.which("bash")
        if not bash:
            raise RuntimeError("bash was not found on PATH.")
        cmd = [bash, str(comp_root / "Install-Skill.sh"), "Project", str(project_dir)]
        if upgrade:
            cmd.append("--upgrade")
    else:
        raise ValueError(f"Unsupported installer kind: {installer_kind}")
    return subprocess.run(cmd, capture_output=True, text=True)


def record_check(results: list[tuple[str, bool, str]], name: str, passed: bool, detail: str = "") -> None:
    results.append((name, passed, detail))
    status = "PASS" if passed else "FAIL"
    suffix = f" -- {detail}" if detail else ""
    print(f"[{status}] {name}{suffix}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Test non-destructive skill -Upgrade behavior.")
    parser.add_argument(
        "--installer",
        choices=["auto", "ps1", "sh"],
        default="auto",
        help="Installer to test (default: ps1 on Windows, sh on POSIX).",
    )
    args = parser.parse_args()

    installer_kind = args.installer
    if installer_kind == "auto":
        installer_kind = "ps1" if os.name == "nt" else "sh"

    repo_root = Path(__file__).resolve().parents[2]
    print(f"Running upgrade safety test (installer={installer_kind}, repo={repo_root})")

    repo_before = snapshot_directory(repo_root)
    results: list[tuple[str, bool, str]] = []

    with tempfile.TemporaryDirectory(prefix="maui-upgrade-test-") as tmp:
        tmp_path = Path(tmp)
        project_dir = tmp_path / "FakeMauiApp"
        repo_copy = tmp_path / "repo_copy"

        # Step 1: Create minimal fake MAUI project & isolated copy of the repo
        create_fake_maui_project(project_dir)
        copy_repo_to_temp(repo_root, repo_copy)

        # Step 2: Fresh install with -SkipDevFlow -SkipCli
        fresh_proc = run_installer(repo_copy, project_dir, installer_kind, upgrade=False)
        record_check(
            results,
            "fresh-install-exit-code",
            fresh_proc.returncode == 0,
            f"exit={fresh_proc.returncode}" if fresh_proc.returncode != 0 else "installed cleanly",
        )
        if fresh_proc.returncode != 0:
            print("--- Fresh Install STDOUT ---")
            print(fresh_proc.stdout)
            print("--- Fresh Install STDERR ---")
            print(fresh_proc.stderr)
            return 1

        # Step 3: Simulate student work across Learning/*.md, MAUI-Agent-Mode.json, AGENTS.md, and stale skill file
        learning_dir = project_dir / "Learning"
        learning_md_files = sorted(learning_dir.glob("*.md"))
        record_check(
            results,
            "learning-md-files-created",
            len(learning_md_files) >= 6,
            f"found {len(learning_md_files)} markdown files",
        )

        markers: dict[str, str] = {}
        for md_file in learning_md_files:
            marker = f"<!-- STUDENT_MARKER:{md_file.name} -->"
            markers[md_file.name] = marker
            existing = md_file.read_text(encoding="utf-8")
            md_file.write_text(existing.rstrip("\n") + f"\n\n{marker}\n", encoding="utf-8")

        mode_file = project_dir / ".agents" / "MAUI-Agent-Mode.json"
        mode_data = json.loads(mode_file.read_text(encoding="utf-8-sig"))
        mode_data["studentCapabilityMode"] = False
        mode_data["testManagementMode"] = "student"
        mode_file.write_text(json.dumps(mode_data, indent=2) + "\n", encoding="utf-8")

        agents_md = project_dir / "AGENTS.md"
        agents_md.write_text(
            agents_md.read_text(encoding="utf-8").rstrip("\n") + f"\n\n{STUDENT_AGENTS_LINE}\n",
            encoding="utf-8",
        )

        stale_file = project_dir / ".agents" / "skills" / "maui-k12-baton-workflow" / "references" / "stale.md"
        stale_file.parent.mkdir(parents=True, exist_ok=True)
        stale_file.write_text("# Stale leftover file that must be removed on upgrade\n", encoding="utf-8")

        # Step 4: Modify AGENTS.md template inside repo_copy and run -Upgrade
        template_agents = repo_copy / "project-template" / "AGENTS.md"
        template_agents.write_text(
            template_agents.read_text(encoding="utf-8").rstrip("\n") + f"\n\n{TEMPLATE_UPGRADE_LINE}\n",
            encoding="utf-8",
        )

        upgrade_proc = run_installer(repo_copy, project_dir, installer_kind, upgrade=True)
        record_check(
            results,
            "upgrade-install-exit-code",
            upgrade_proc.returncode == 0,
            f"exit={upgrade_proc.returncode}" if upgrade_proc.returncode != 0 else "upgraded cleanly",
        )
        if upgrade_proc.returncode != 0:
            print("--- Upgrade STDOUT ---")
            print(upgrade_proc.stdout)
            print("--- Upgrade STDERR ---")
            print(upgrade_proc.stderr)

        # Step 5: Assertions
        # 5a. All Learning/*.md student markers preserved
        missing_markers: list[str] = []
        for fname, marker in markers.items():
            target = learning_dir / fname
            if not target.is_file() or marker not in target.read_text(encoding="utf-8"):
                missing_markers.append(fname)
        record_check(
            results,
            "learning-md-markers-preserved",
            len(missing_markers) == 0,
            "all preserved" if not missing_markers else f"missing in: {missing_markers}",
        )

        # 5b. .agents/MAUI-Agent-Mode.json preserved modified values
        mode_after = json.loads(mode_file.read_text(encoding="utf-8-sig"))
        mode_ok = (
            mode_after.get("studentCapabilityMode") is False
            and mode_after.get("testManagementMode") == "student"
        )
        record_check(
            results,
            "agent-mode-json-preserved",
            mode_ok,
            f"studentCapabilityMode={mode_after.get('studentCapabilityMode')}, testManagementMode={mode_after.get('testManagementMode')}",
        )

        # 5c. AGENTS.md not overwritten & AGENTS.md.new created with updated template line
        agents_after_text = agents_md.read_text(encoding="utf-8")
        agents_preserved = (
            STUDENT_AGENTS_LINE in agents_after_text
            and TEMPLATE_UPGRADE_LINE not in agents_after_text
        )
        record_check(
            results,
            "agents-md-original-preserved",
            agents_preserved,
            "student line intact and template change not overwritten onto AGENTS.md",
        )

        agents_new = project_dir / "AGENTS.md.new"
        agents_new_ok = (
            agents_new.is_file()
            and TEMPLATE_UPGRADE_LINE in agents_new.read_text(encoding="utf-8")
        )
        record_check(
            results,
            "agents-md-new-created-with-update",
            agents_new_ok,
            "AGENTS.md.new present with updated template line" if agents_new_ok else "AGENTS.md.new missing or missing updated line",
        )

        # 5d. stale.md deleted and installed skills match repo_copy byte-for-byte (excluding evals/)
        record_check(
            results,
            "stale-skill-file-removed",
            not stale_file.exists(),
            "stale.md deleted" if not stale_file.exists() else "stale.md still exists!",
        )

        expected_main = collect_skill_hashes(repo_copy / "skills" / "maui-k12-baton-workflow", exclude_evals=True)
        actual_main = collect_skill_hashes(project_dir / ".agents" / "skills" / "maui-k12-baton-workflow", exclude_evals=False)
        record_check(
            results,
            "main-skill-matches-repo",
            expected_main == actual_main,
            f"{len(actual_main)} files match" if expected_main == actual_main else f"diff: expected {len(expected_main)}, got {len(actual_main)}",
        )

        expected_comp = collect_skill_hashes(
            repo_copy / "companion-skills" / "maui-step-guide-author" / "skills" / "maui-step-guide-author",
            exclude_evals=True,
        )
        actual_comp = collect_skill_hashes(project_dir / ".agents" / "skills" / "maui-step-guide-author", exclude_evals=False)
        record_check(
            results,
            "companion-skill-matches-repo",
            expected_comp == actual_comp,
            f"{len(actual_comp)} files match" if expected_comp == actual_comp else f"diff: expected {len(expected_comp)}, got {len(actual_comp)}",
        )

        # 5d-2. Installed project Scripts/ match template byte-for-byte and Validate-Learning-Book.py runs from installed project
        installed_script_mismatches: list[str] = []
        for sname in (
            "Export-Docs-Pdfs.py",
            "Generate-Layout-Anatomy.py",
            "Generate-Learning-Book-Pdf.py",
            "Validate-Learning-Book.py",
        ):
            src_s = repo_copy / "project-template" / "Scripts" / sname
            dst_s = project_dir / "Scripts" / sname
            if not dst_s.is_file() or sha256_bytes(src_s) != sha256_bytes(dst_s):
                installed_script_mismatches.append(sname)
        record_check(
            results,
            "installed-scripts-match-template",
            len(installed_script_mismatches) == 0,
            "all 4 PDF/anatomy/validator scripts match" if not installed_script_mismatches else f"mismatch: {installed_script_mismatches}",
        )

        legacy_guide = project_dir / "Learning" / "Guides" / "00-Legacy-Check.md"
        legacy_guide.parent.mkdir(parents=True, exist_ok=True)
        legacy_guide.write_text(
            "# מדריך קיים מ-v1.14.2\n\n```\nplain fence\n```\n\n#### הקוד המלא\n```xml\n<!-- ... -->\n```\n",
            encoding="utf-8",
        )
        installed_vlb = project_dir / "Scripts" / "Validate-Learning-Book.py"
        vlb_check_code = (
            "import importlib.util, sys; from pathlib import Path; "
            "spec = importlib.util.spec_from_file_location('ivlb', sys.argv[1]); "
            "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); "
            "g = Path(sys.argv[2]); "
            "di, dw = m.validate_guide_markdown_file(g); "
            "si, sw = m.validate_guide_markdown_file(g, strict_guides=True); "
            "assert di == [] and len(dw) == 2, (di, dw); "
            "assert len(si) == 2 and sw == [], (si, sw)"
        )
        vlb_proc = subprocess.run(
            [sys.executable, "-c", vlb_check_code, str(installed_vlb), str(legacy_guide)],
            cwd=project_dir,
            capture_output=True,
            text=True,
        )
        record_check(
            results,
            "installed-validator-compat-and-strict",
            vlb_proc.returncode == 0,
            "legacy guide passes default (warnings only) and fails strict_guides=True" if vlb_proc.returncode == 0 else vlb_proc.stderr.strip(),
        )

        # 5d-3. Standalone companion installer (maui-step-guide-author) works without maui-k12-baton-workflow
        standalone_dir = tmp_path / "standalone_maui_app"
        create_fake_maui_project(standalone_dir)
        st_fresh = run_standalone_companion_installer(repo_copy, standalone_dir, installer_kind, upgrade=False)
        record_check(
            results,
            "standalone-companion-fresh-install",
            st_fresh.returncode == 0,
            "installed cleanly without baton" if st_fresh.returncode == 0 else st_fresh.stderr.strip(),
        )
        st_baton_absent = not (standalone_dir / ".agents" / "skills" / "maui-k12-baton-workflow").exists()
        st_skill_ok = collect_skill_hashes(standalone_dir / ".agents" / "skills" / "maui-step-guide-author", exclude_evals=False) == expected_comp
        st_script_mismatches: list[str] = []
        for sname in (
            "Export-Docs-Pdfs.py",
            "Generate-Layout-Anatomy.py",
            "Generate-Learning-Book-Pdf.py",
            "Validate-Learning-Book.py",
        ):
            src_s = repo_copy / "project-template" / "Scripts" / sname
            dst_s = standalone_dir / "Scripts" / sname
            if not dst_s.is_file() or sha256_bytes(src_s) != sha256_bytes(dst_s):
                st_script_mismatches.append(sname)
        record_check(
            results,
            "standalone-companion-scripts-and-isolation",
            st_baton_absent and st_skill_ok and not st_script_mismatches,
            "all 4 scripts match & baton absent" if (st_baton_absent and st_skill_ok and not st_script_mismatches) else f"baton_absent={st_baton_absent}, skill_ok={st_skill_ok}, mismatches={st_script_mismatches}",
        )
        st_user_guide = standalone_dir / "Learning" / "Guides" / "Custom-Student-Guide.md"
        st_user_guide.write_text("# STUDENT_STANDALONE_MARKER\n", encoding="utf-8")
        st_upgrade = run_standalone_companion_installer(repo_copy, standalone_dir, installer_kind, upgrade=True)
        st_preserved = st_upgrade.returncode == 0 and "STUDENT_STANDALONE_MARKER" in st_user_guide.read_text(encoding="utf-8")
        record_check(
            results,
            "standalone-companion-upgrade-preserves-guides",
            st_preserved,
            "student guide preserved on standalone --upgrade" if st_preserved else f"rc={st_upgrade.returncode}, stderr={st_upgrade.stderr.strip()}",
        )

    # 5e. Real repository directory was not modified at all
    repo_after = snapshot_directory(repo_root)
    added = sorted(set(repo_after.keys()) - set(repo_before.keys()))
    removed = sorted(set(repo_before.keys()) - set(repo_after.keys()))
    modified = sorted(k for k in (set(repo_before.keys()) & set(repo_after.keys())) if repo_before[k] != repo_after[k])
    repo_clean = not added and not removed and not modified
    record_check(
        results,
        "repo-directory-unmodified",
        repo_clean,
        "zero writes to repository" if repo_clean else f"added={added}, removed={removed}, modified={modified}",
    )

    passed_count = sum(1 for _, ok, _ in results if ok)
    total_count = len(results)
    print(f"\nSummary: {passed_count}/{total_count} checks passed.")
    return 0 if passed_count == total_count else 1


if __name__ == "__main__":
    sys.exit(main())
