#!/usr/bin/env python3
"""
Run-Evals.py
------------
Deterministic validator and evaluation assertion grader for the MAUI K12 Baton Workflow package.

Capabilities:
1. Validates schema and assertions of all `evals.json` files in the repository.
2. Verifies that any file path listed in an eval's `"files"` array exists in the repository.
3. Verifies byte-for-byte parity between shared scripts in `companion-skills/` and `project-template/Scripts/`,
   and between `project-template/Learning/AI-And-External-Code-Attribution.md` and `Setup-Skills.ps1/.sh`.
4. Verifies 1-to-1 file inventory accuracy and version/release-notes completeness (1.4.1, 1.4.0, 1.3.0, 1.2.0)
   in root `PACKAGE-MANIFEST.md`, companion `PACKAGE-MANIFEST.md`, `README.md`, and `CITATION.cff` (`cff-version: 1.2.0`),
   and ensures zero `__pycache__` or `.pyc` artifacts exist in the repository or manifests.
5. Verifies `Install-Skill.sh` and `Install-Skill.ps1` invoke `Ensure-Maui-DevFlow` strictly inside the `Project` branch,
   support `--skip-devflow` / `-SkipDevFlow`, skip `net9.0-android` projects, pin `0.1.0-preview.14.26531.2` on initial install,
   succeed when Python is absent, and that `Validate-Maui-ObsoleteApis.sh` catches `!= 'Debug'` and `#if !DEBUG` leaks
   both with and without Python.
6. Grades agent responses against deterministic assertions and rejects incomplete/mismatched `--responses` files.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ALLOWED_ASSERTION_KEYS = {
    "starts_with",
    "ends_with",
    "ends_with_any",
    "must_contain",
    "must_not_contain",
    "must_match_regex",
    "must_not_match_regex",
    "max_workflow_stages_in_response",
}


def strip_outer_code_fence(text: str) -> str:
    """If a model wrapped its entire response in a single ```...``` fence, unwrap it before checking starts_with/ends_with."""
    stripped = text.strip()
    if stripped.startswith("```") and stripped.endswith("```"):
        lines = stripped.splitlines()
        if len(lines) >= 3 and lines[-1].strip() == "```":
            inner = "\n".join(lines[1:-1])
            if "```" not in inner:
                return inner.strip()
    return stripped


def grade_response(assertions: dict[str, object], response_text: str) -> list[str]:
    """Evaluate a single response string against an eval case's assertions. Returns list of failure messages."""
    failures: list[str] = []
    normalized = strip_outer_code_fence(response_text.replace("\r\n", "\n"))

    if not normalized:
        return ["Response is empty."]

    if "starts_with" in assertions:
        expected_start = str(assertions["starts_with"]).strip()
        if not normalized.startswith(expected_start):
            failures.append(f"starts_with failed: expected prefix {expected_start!r}")

    if "ends_with" in assertions:
        expected_end = str(assertions["ends_with"]).strip()
        if not normalized.endswith(expected_end):
            failures.append(f"ends_with failed: expected suffix {expected_end!r}")

    if "ends_with_any" in assertions:
        candidates = [str(item).strip() for item in assertions["ends_with_any"]]
        if not any(normalized.endswith(candidate) for candidate in candidates):
            failures.append(f"ends_with_any failed: response did not end with any of {candidates!r}")

    for substr in assertions.get("must_contain", []):
        if str(substr) not in normalized:
            failures.append(f"must_contain failed: missing {substr!r}")

    for substr in assertions.get("must_not_contain", []):
        if str(substr) in normalized:
            failures.append(f"must_not_contain failed: forbidden substring present {substr!r}")

    for pattern in assertions.get("must_match_regex", []):
        if not re.search(str(pattern), normalized):
            failures.append(f"must_match_regex failed: pattern {pattern!r} did not match")

    for pattern in assertions.get("must_not_match_regex", []):
        if re.search(str(pattern), normalized):
            failures.append(f"must_not_match_regex failed: forbidden pattern {pattern!r} matched")

    if "max_workflow_stages_in_response" in assertions:
        max_stages = int(assertions["max_workflow_stages_in_response"])
        stage_matches = re.findall(r"(?m)^Workflow Stage:\s*[A-Z_]+\s*$", normalized)
        if len(stage_matches) > max_stages:
            failures.append(
                f"max_workflow_stages_in_response failed: found {len(stage_matches)} stages ({stage_matches}), max allowed is {max_stages}"
            )

    return failures


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_all_evals(repo_root: Path) -> tuple[dict[str, dict[str, object]], list[str]]:
    errors: list[str] = []
    all_cases: dict[str, dict[str, object]] = {}

    eval_files = [
        repo_root / "skills/maui-k12-baton-workflow/evals/evals.json",
        repo_root / "companion-skills/maui-step-guide-author/skills/maui-step-guide-author/evals/evals.json",
    ]

    for eval_file in eval_files:
        if not eval_file.is_file():
            errors.append(f"Missing eval file: {eval_file}")
            continue

        try:
            data = json.loads(eval_file.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"Invalid JSON in {eval_file}: {exc}")
            continue

        evals = data.get("evals")
        if not isinstance(evals, list) or not evals:
            errors.append(f"{eval_file}: 'evals' must be a non-empty list.")
            continue

        for item in evals:
            eval_id = item.get("id")
            if not eval_id or not isinstance(eval_id, str):
                errors.append(f"{eval_file}: eval entry missing string 'id'.")
                continue
            if eval_id in all_cases:
                errors.append(f"{eval_file}: duplicate eval id '{eval_id}'.")
            all_cases[eval_id] = item

            for req_key in ("prompt", "expected_output", "assertions", "files"):
                if req_key not in item:
                    errors.append(f"{eval_file} [{eval_id}]: missing required key '{req_key}'.")

            assertions = item.get("assertions", {})
            if not isinstance(assertions, dict) or not assertions:
                errors.append(f"{eval_file} [{eval_id}]: 'assertions' must be a non-empty object.")
            else:
                unknown = set(assertions.keys()) - ALLOWED_ASSERTION_KEYS
                if unknown:
                    errors.append(f"{eval_file} [{eval_id}]: unknown assertion keys {sorted(unknown)}.")

            for ref_file in item.get("files", []):
                ref_path = repo_root / ref_file
                if not ref_path.exists():
                    errors.append(f"{eval_file} [{eval_id}]: referenced file does not exist in repo: '{ref_file}'")

    return all_cases, errors


def validate_shared_files(repo_root: Path) -> list[str]:
    errors: list[str] = []
    shared_pairs = [
        (
            "companion-skills/maui-step-guide-author/skills/maui-step-guide-author/scripts/generate_book_pdf.py",
            "project-template/Scripts/Generate-Learning-Book-Pdf.py",
        ),
        (
            "companion-skills/maui-step-guide-author/skills/maui-step-guide-author/scripts/capture_mockup_blocks.py",
            "project-template/Scripts/Capture-Mockup-Blocks.py",
        ),
        (
            "companion-skills/maui-step-guide-author/skills/maui-step-guide-author/scripts/validate_learning_book.py",
            "project-template/Scripts/Validate-Learning-Book.py",
        ),
        (
            "companion-skills/maui-step-guide-author/skills/maui-step-guide-author/scripts/validate_bagrut_compliance.py",
            "project-template/Scripts/Validate-Bagrut-Compliance.py",
        ),
        (
            "companion-skills/maui-step-guide-author/skills/maui-step-guide-author/scripts/generate_architecture_diagrams.py",
            "project-template/Scripts/Generate-Architecture-Diagrams.py",
        ),
        (
            "companion-skills/maui-step-guide-author/skills/maui-step-guide-author/scripts/ensure_maui_devflow.py",
            "project-template/Scripts/Ensure-Maui-DevFlow.py",
        ),
        (
            "companion-skills/maui-step-guide-author/skills/maui-step-guide-author/scripts/ensure_test_project.py",
            "project-template/Scripts/Ensure-Test-Project.py",
        ),
        (
            "companion-skills/maui-step-guide-author/skills/maui-step-guide-author/scripts/export_docs_pdfs.py",
            "project-template/Scripts/Export-Docs-Pdfs.py",
        ),
        (
            "companion-skills/maui-step-guide-author/skills/maui-step-guide-author/scripts/generate_layout_anatomy.py",
            "project-template/Scripts/Generate-Layout-Anatomy.py",
        ),
        (
            "companion-skills/maui-step-guide-author/skills/maui-step-guide-author/scripts/validate_tests.py",
            "project-template/Scripts/Validate-Tests.py",
        ),
        (
            "companion-skills/maui-step-guide-author/skills/maui-step-guide-author/scripts/requirements-learning-book.txt",
            "project-template/Scripts/Learning-Book-Requirements.txt",
        ),
    ]

    for src_rel, dst_rel in shared_pairs:
        src_p = repo_root / src_rel
        dst_p = repo_root / dst_rel
        if not src_p.is_file():
            errors.append(f"Missing canonical companion script: {src_rel}")
        elif not dst_p.is_file():
            errors.append(f"Missing project-template copy: {dst_rel}")
        elif sha256_file(src_p) != sha256_file(dst_p):
            errors.append(f"Out-of-sync shared file: {src_rel} != {dst_rel}")

    # Verify Learning templates match embedded heredocs in Setup-Skills.ps1 and Setup-Skills.sh
    setup_ps1 = (repo_root / "project-template/Scripts/Setup-Skills.ps1").read_text(encoding="utf-8")
    setup_sh = (repo_root / "project-template/Scripts/Setup-Skills.sh").read_text(encoding="utf-8")
    for tpl_rel in (
        "project-template/Learning/AI-And-External-Code-Attribution.md",
        "project-template/Learning/Student-Mastery.md",
        "project-template/Learning/Current-Phase.md",
    ):
        tpl_text = (repo_root / tpl_rel).read_text(encoding="utf-8").strip()
        if tpl_text not in setup_ps1:
            errors.append(f"{tpl_rel} does not match embedded template in Setup-Skills.ps1.")
        if tpl_text not in setup_sh:
            errors.append(f"{tpl_rel} does not match embedded template in Setup-Skills.sh.")

    return errors


def validate_package_manifests(repo_root: Path) -> list[str]:
    errors: list[str] = []
    actual_repo_files: list[str] = []
    for p in sorted(repo_root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(repo_root).as_posix()
        if rel.startswith(".git/") or rel.startswith("dist/"):
            continue
        if "__pycache__" in rel or rel.endswith(".pyc"):
            continue
        actual_repo_files.append(rel)

    version_file = repo_root / "VERSION"
    if not version_file.is_file():
        errors.append("Missing root VERSION file.")
        pkg_version = ""
    else:
        pkg_version = version_file.read_text(encoding="utf-8-sig").strip()

    # Run scripts/Check-Version.py to enforce single-source VERSION across the repository
    check_ver_script = repo_root / "scripts/Check-Version.py"
    if not check_ver_script.is_file():
        errors.append("Missing scripts/Check-Version.py")
    else:
        ver_proc = subprocess.run(
            [sys.executable, str(check_ver_script), "--root", str(repo_root)],
            capture_output=True,
            text=True,
        )
        if ver_proc.returncode != 0:
            errors.append(f"scripts/Check-Version.py failed:\n{ver_proc.stdout}{ver_proc.stderr}".strip())

    changelog_path = repo_root / "CHANGELOG.md"
    if not changelog_path.is_file():
        errors.append("Missing CHANGELOG.md")
    else:
        cl_text = changelog_path.read_text(encoding="utf-8-sig")
        for hist_ver in ("1.12.0", "1.11.0", "1.10.0", "1.9.3", "1.9.2", "1.9.1", "1.9.0", "1.8.1", "1.8.0", "1.7.0", "1.6.0", "1.5.9", "1.5.8", "1.5.7", "1.5.6", "1.5.5", "1.5.4", "1.5.3", "1.5.2", "1.5.1", "1.5.0", "1.4.1", "1.4.0", "1.3.0", "1.2.0"):
            if f"## [{hist_ver}]" not in cl_text:
                errors.append(f"CHANGELOG.md is missing release heading '## [{hist_ver}]'.")
        if "Vanilla C# MVVM Policy" not in cl_text:
            errors.append("CHANGELOG.md is missing the Vanilla C# MVVM Policy release note.")

    manifest_path = repo_root / "PACKAGE-MANIFEST.md"
    if not manifest_path.is_file():
        errors.append("Missing root PACKAGE-MANIFEST.md")
    else:
        mtext = manifest_path.read_text(encoding="utf-8")
        if "__pycache__" in mtext or ".pyc" in mtext:
            errors.append("PACKAGE-MANIFEST.md contains forbidden __pycache__ / .pyc entries.")
        if pkg_version and f"Version: {pkg_version}" not in mtext:
            errors.append(f"PACKAGE-MANIFEST.md must declare 'Version: {pkg_version}'.")
        if "CHANGELOG.md" not in mtext or "VERSIONING.md" not in mtext:
            errors.append("PACKAGE-MANIFEST.md must point to CHANGELOG.md and VERSIONING.md.")
        m_inv = re.search(
            r"## Complete Package File Inventory \((?P<count>\d+) Files\)\s*```text\n(?P<block>.*?)```",
            mtext,
            re.DOTALL,
        )
        if not m_inv:
            errors.append("PACKAGE-MANIFEST.md missing '## Complete Package File Inventory (N Files)' text block.")
        else:
            declared_count = int(m_inv.group("count"))
            declared_files = [line.strip() for line in m_inv.group("block").strip().splitlines() if line.strip()]
            if declared_count != len(actual_repo_files):
                errors.append(
                    f"PACKAGE-MANIFEST.md header declares {declared_count} files, but repository has {len(actual_repo_files)} files."
                )
            missing_in_manifest = sorted(set(actual_repo_files) - set(declared_files))
            extra_in_manifest = sorted(set(declared_files) - set(actual_repo_files))
            if missing_in_manifest:
                errors.append(f"PACKAGE-MANIFEST.md is missing {len(missing_in_manifest)} repo file(s): {missing_in_manifest}")
            if extra_in_manifest:
                errors.append(f"PACKAGE-MANIFEST.md lists {len(extra_in_manifest)} non-existent file(s): {extra_in_manifest}")

    # Validate CITATION.cff and README.md versions
    cff_path = repo_root / "CITATION.cff"
    if cff_path.is_file():
        cff_text = cff_path.read_text(encoding="utf-8")
        if "cff-version: 1.2.0" not in cff_text:
            errors.append("CITATION.cff must declare 'cff-version: 1.2.0'.")
        if pkg_version and f"version: {pkg_version}" not in cff_text:
            errors.append(f"CITATION.cff must declare 'version: {pkg_version}'.")

    readme_path = repo_root / "README.md"
    if readme_path.is_file():
        rtext = readme_path.read_text(encoding="utf-8")
        if pkg_version and f"(v{pkg_version})" not in rtext:
            errors.append(f"README.md must reference package version '(v{pkg_version})'.")

    comp_root = repo_root / "companion-skills/maui-step-guide-author"
    comp_manifest_path = comp_root / "PACKAGE-MANIFEST.md"
    if comp_manifest_path.is_file():
        actual_comp_files = sorted(
            p.relative_to(comp_root).as_posix()
            for p in comp_root.rglob("*")
            if p.is_file() and "__pycache__" not in p.as_posix() and not p.name.endswith(".pyc")
        )
        ctext = comp_manifest_path.read_text(encoding="utf-8")
        if pkg_version and f"Version: {pkg_version}" not in ctext:
            errors.append(f"companion PACKAGE-MANIFEST.md must declare 'Version: {pkg_version}'.")
        c_inv = re.search(r"## Included Files\s*```text\n(?P<block>.*?)```", ctext, re.DOTALL)
        if not c_inv:
            errors.append("companion PACKAGE-MANIFEST.md missing '## Included Files' text block.")
        else:
            c_declared = [line.strip() for line in c_inv.group("block").strip().splitlines() if line.strip()]
            c_missing = sorted(set(actual_comp_files) - set(c_declared))
            c_extra = sorted(set(c_declared) - set(actual_comp_files))
            if c_missing:
                errors.append(f"companion PACKAGE-MANIFEST.md missing file(s): {c_missing}")
            if c_extra:
                errors.append(f"companion PACKAGE-MANIFEST.md lists non-existent file(s): {c_extra}")

    return errors


def validate_install_and_compliance_scripts(repo_root: Path) -> list[str]:
    errors: list[str] = []
    sh_text = (repo_root / "scripts/Install-Skill.sh").read_text(encoding="utf-8")
    esac_idx = sh_text.rfind("esac")
    devflow_sh_idx = sh_text.find("Ensure-Maui-DevFlow.sh")
    if devflow_sh_idx == -1 or (esac_idx != -1 and devflow_sh_idx > esac_idx):
        errors.append("scripts/Install-Skill.sh: Ensure-Maui-DevFlow.sh must be invoked inside the Project case before 'esac'.")
    if "--skip-devflow" not in sh_text:
        errors.append("scripts/Install-Skill.sh: missing --skip-devflow opt-out support.")
    if "--skip-cli" not in sh_text:
        errors.append("scripts/Install-Skill.sh: missing --skip-cli opt-out support.")

    ps_text = (repo_root / "scripts/Install-Skill.ps1").read_text(encoding="utf-8")
    codex_idx = ps_text.find('if ($Target -eq "Codex")')
    devflow_ps_idx = ps_text.find("Ensure-Maui-DevFlow.ps1")
    if devflow_ps_idx == -1 or (codex_idx != -1 and devflow_ps_idx > codex_idx):
        errors.append("scripts/Install-Skill.ps1: Ensure-Maui-DevFlow.ps1 must be invoked inside the Project block before its 'return'.")
    if "SkipDevFlow" not in ps_text:
        errors.append("scripts/Install-Skill.ps1: missing -SkipDevFlow opt-out support.")
    if "SkipCli" not in ps_text:
        errors.append("scripts/Install-Skill.ps1: missing -SkipCli opt-out support.")

    ensure_ps1_text = (repo_root / "project-template/Scripts/Ensure-Maui-DevFlow.ps1").read_text(encoding="utf-8")
    if "function Ensure-DevFlowCli" not in ensure_ps1_text or "Microsoft.Maui.Cli" not in ensure_ps1_text:
        errors.append("project-template/Scripts/Ensure-Maui-DevFlow.ps1: missing Ensure-DevFlowCli / Microsoft.Maui.Cli installation.")
    ensure_py_text = (repo_root / "project-template/Scripts/Ensure-Maui-DevFlow.py").read_text(encoding="utf-8")
    if 'shutil.which("maui")' not in ensure_py_text or "Microsoft.Maui.Cli" not in ensure_py_text:
        errors.append("project-template/Scripts/Ensure-Maui-DevFlow.py: missing shutil.which('maui') / Microsoft.Maui.Cli installation.")

    # Run Validate-Bagrut-Compliance.py on project-template and ensure it does NOT print RESULT: PASS
    proc = subprocess.run(
        [sys.executable, str(repo_root / "project-template/Scripts/Validate-Bagrut-Compliance.py"), "--project-root", str(repo_root / "project-template")],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        errors.append(f"Validate-Bagrut-Compliance.py failed on project-template: {proc.stdout} {proc.stderr}")
    elif "RESULT: PASS" in proc.stdout:
        errors.append("Validate-Bagrut-Compliance.py must NEVER print 'RESULT: PASS' as if implementation correctness were proven.")
    elif "DECLARATION_CHECK_OK" not in proc.stdout:
        errors.append("Validate-Bagrut-Compliance.py did not output expected 'RESULT: DECLARATION_CHECK_OK'.")

    # Behavioral regression tests for Ensure-Maui-DevFlow & Validate-Maui-ObsoleteApis
    ensure_py = repo_root / "project-template/Scripts/Ensure-Maui-DevFlow.py"
    ensure_sh = repo_root / "project-template/Scripts/Ensure-Maui-DevFlow.sh"
    obsolete_sh = repo_root / "project-template/Scripts/Validate-Maui-ObsoleteApis.sh"
    obsolete_ps1 = repo_root / "project-template/Scripts/Validate-Maui-ObsoleteApis.ps1"

    with tempfile.TemporaryDirectory(prefix="maui_eval_test_") as tmp_dir:
        tmp_path = Path(tmp_dir)

        # 1. net9.0-android project MUST be skipped by Ensure-Maui-DevFlow
        net9_dir = tmp_path / "net9_app"
        net9_dir.mkdir()
        net9_csproj = net9_dir / "SampleNet9.csproj"
        net9_mp = net9_dir / "MauiProgram.cs"
        net9_csproj.write_text(
            '<Project Sdk="Microsoft.NET.Sdk">\n  <PropertyGroup>\n    <TargetFrameworks>net9.0-android;net9.0-ios</TargetFrameworks>\n    <UseMaui>true</UseMaui>\n  </PropertyGroup>\n</Project>\n',
            encoding="utf-8",
        )
        net9_mp.write_text(
            "using Microsoft.Extensions.Logging;\npublic static class MauiProgram {\n    public static MauiApp CreateMauiApp() {\n        var builder = MauiApp.CreateBuilder();\n        return builder.Build();\n    }\n}\n",
            encoding="utf-8",
        )
        res_net9 = subprocess.run([sys.executable, str(ensure_py), "--project-root", str(net9_dir)], capture_output=True, text=True)
        if res_net9.returncode != 0 or "[SKIP]" not in res_net9.stdout:
            errors.append(f"Ensure-Maui-DevFlow.py did not skip net9.0-android project: {res_net9.stdout}")
        if "Microsoft.Maui.DevFlow" in net9_csproj.read_text(encoding="utf-8") or "AddMauiDevFlowAgent" in net9_mp.read_text(encoding="utf-8"):
            errors.append("Ensure-Maui-DevFlow.py injected DevFlow into a net9.0-android project!")

        # 2. net10.0-android project MUST receive pinned 0.1.0-preview.14.26531.2 on initial install
        net10_dir = tmp_path / "net10_app"
        net10_dir.mkdir()
        net10_csproj = net10_dir / "SampleNet10.csproj"
        net10_mp = net10_dir / "MauiProgram.cs"
        net10_csproj.write_text(
            '<Project Sdk="Microsoft.NET.Sdk">\n  <PropertyGroup>\n    <TargetFrameworks>net10.0-android;net10.0-windows10.0.19041.0</TargetFrameworks>\n    <UseMaui>true</UseMaui>\n  </PropertyGroup>\n</Project>\n',
            encoding="utf-8",
        )
        net10_mp.write_text(
            "using Microsoft.Extensions.Logging;\npublic static class MauiProgram {\n    public static MauiApp CreateMauiApp() {\n        var builder = MauiApp.CreateBuilder();\n        return builder.Build();\n    }\n}\n",
            encoding="utf-8",
        )

        # 3. Leak test project: Condition="'$(Configuration)' != 'Debug'" and #if !DEBUG MUST fail!
        leak_dir = tmp_path / "leak_app"
        leak_dir.mkdir()
        leak_csproj = leak_dir / "LeakApp.csproj"
        leak_mp = leak_dir / "MauiProgram.cs"
        leak_csproj.write_text(
            '<Project Sdk="Microsoft.NET.Sdk">\n  <ItemGroup Condition="\'$(Configuration)\' != \'Debug\'">\n    <PackageReference Include="Microsoft.Maui.DevFlow.Agent" Version="0.1.0-preview.14.26531.2" />\n  </ItemGroup>\n</Project>\n',
            encoding="utf-8",
        )
        leak_mp.write_text(
            "#if !DEBUG\nusing Microsoft.Maui.DevFlow.Agent;\n#endif\npublic static class MauiProgram {\n    public static void Init() {\n#if !DEBUG\n        builder.AddMauiDevFlowAgent();\n#endif\n    }\n}\n",
            encoding="utf-8",
        )

        # 4. SetProperty(ref ...) soft-gate test project (ViewModels vs Views/Controls & Student-Mastery.md)
        sp_dir = tmp_path / "setprop_app"
        (sp_dir / "ViewModels").mkdir(parents=True)
        (sp_dir / "Views").mkdir(parents=True)
        (sp_dir / "Controls").mkdir(parents=True)
        (sp_dir / "Learning").mkdir(parents=True)
        (sp_dir / "ViewModels/ExampleViewModel.cs").write_text(
            "public class ExampleViewModel {\n    private string _title = \"\";\n    public string Title {\n        get => _title;\n        set => SetProperty(ref _title, value);\n    }\n}\n",
            encoding="utf-8",
        )
        (sp_dir / "Views/CustomView.cs").write_text(
            "public class CustomView {\n    private string _label = \"\";\n    public void Update(string v) => SetProperty(ref _label, v);\n}\n",
            encoding="utf-8",
        )
        (sp_dir / "Controls/BadgeControl.cs").write_text(
            "public class BadgeControl {\n    private int _count;\n    public void SetCount(int c) => SetProperty(ref _count, c);\n}\n",
            encoding="utf-8",
        )
        default_mastery = (repo_root / "project-template/Learning/Student-Mastery.md").read_text(encoding="utf-8")
        (sp_dir / "Learning/Student-Mastery.md").write_text(default_mastery, encoding="utf-8")

        if os.name != "nt" and Path("/bin/bash").exists():
            # Create a bin directory without python/python3 to test Python-less Bash execution
            no_py_bin = tmp_path / "no_py_bin"
            no_py_bin.mkdir()
            for tool in ("bash", "sh", "awk", "grep", "sed", "find", "sort", "tr", "dirname", "basename", "mkdir", "cp", "mv", "rm", "cat", "cmp", "chmod", "head", "wc", "id"):
                for sys_dir in ("/usr/bin", "/bin"):
                    cand = Path(sys_dir) / tool
                    if cand.exists():
                        (no_py_bin / tool).symlink_to(cand)
                        break

            no_py_env = {**os.environ, "PATH": str(no_py_bin), "MAUI_NO_PYTHON_INSTALL": "1", "MAUI_SKIP_DEVFLOW_CLI": "1"}
            res_nopy_inject = subprocess.run(["/bin/bash", str(ensure_sh), str(net10_dir), "--skip-cli"], env=no_py_env, capture_output=True, text=True)
            if res_nopy_inject.returncode != 0:
                errors.append(f"Ensure-Maui-DevFlow.sh failed when Python was absent: {res_nopy_inject.stdout} {res_nopy_inject.stderr}")
            if 'Version="0.1.0-preview.14.26531.2"' not in net10_csproj.read_text(encoding="utf-8"):
                errors.append("Ensure-Maui-DevFlow.sh (without Python) did not inject pinned 0.1.0-preview.14.26531.2 into net10.0 .csproj.")
            if "AddMauiDevFlowAgent()" not in net10_mp.read_text(encoding="utf-8"):
                errors.append("Ensure-Maui-DevFlow.sh (without Python) did not inject AddMauiDevFlowAgent() into MauiProgram.cs.")

            res_valid_py = subprocess.run(["/bin/bash", str(obsolete_sh), str(net10_dir)], capture_output=True, text=True)
            if res_valid_py.returncode != 0:
                errors.append(f"Validate-Maui-ObsoleteApis.sh failed on valid net10 Debug-only DevFlow project: {res_valid_py.stdout}")
            res_valid_nopy = subprocess.run(["/bin/bash", str(obsolete_sh), str(net10_dir)], env=no_py_env, capture_output=True, text=True)
            if res_valid_nopy.returncode != 0:
                errors.append(f"Validate-Maui-ObsoleteApis.sh (without Python) failed on valid net10 project: {res_valid_nopy.stdout}")

            res_leak_py = subprocess.run(["/bin/bash", str(obsolete_sh), str(leak_dir)], capture_output=True, text=True)
            if res_leak_py.returncode == 0 or "[RELEASE LEAK]" not in res_leak_py.stdout:
                errors.append("Validate-Maui-ObsoleteApis.sh (with Python) did NOT catch != 'Debug' and #if !DEBUG bypasses!")

            res_leak_nopy = subprocess.run(["/bin/bash", str(obsolete_sh), str(leak_dir)], env=no_py_env, capture_output=True, text=True)
            if res_leak_nopy.returncode == 0 or "[RELEASE LEAK]" not in res_leak_nopy.stdout:
                errors.append("Validate-Maui-ObsoleteApis.sh (without Python) did NOT catch != 'Debug' and #if !DEBUG bypasses!")

            res_sp_warn = subprocess.run(["/bin/bash", str(obsolete_sh), str(sp_dir)], capture_output=True, text=True)
            if res_sp_warn.returncode != 0:
                errors.append(f"Validate-Maui-ObsoleteApis.sh failed (non-zero exit) on SetProperty pedagogical warning: {res_sp_warn.stdout}")
            if "[PEDAGOGICAL WARNING] ViewModels/ExampleViewModel.cs:5 - SetProperty(ref...) detected." not in res_sp_warn.stdout:
                errors.append(f"Validate-Maui-ObsoleteApis.sh did not emit expected SetProperty pedagogical warning for ViewModel: {res_sp_warn.stdout}")
            if "CustomView.cs" in res_sp_warn.stdout or "BadgeControl.cs" in res_sp_warn.stdout:
                errors.append("Validate-Maui-ObsoleteApis.sh did not skip Views/ and Controls/ for SetProperty check!")
        else:
            # Windows / cross-platform Python + PowerShell verification
            res_py_inject = subprocess.run([sys.executable, str(ensure_py), "--project-root", str(net10_dir), "--skip-cli"], capture_output=True, text=True)
            if res_py_inject.returncode != 0:
                errors.append(f"Ensure-Maui-DevFlow.py failed on net10 project: {res_py_inject.stdout} {res_py_inject.stderr}")
            if 'Version="0.1.0-preview.14.26531.2"' not in net10_csproj.read_text(encoding="utf-8"):
                errors.append("Ensure-Maui-DevFlow.py did not inject pinned 0.1.0-preview.14.26531.2 into net10.0 .csproj.")
            if "AddMauiDevFlowAgent()" not in net10_mp.read_text(encoding="utf-8"):
                errors.append("Ensure-Maui-DevFlow.py did not inject AddMauiDevFlowAgent() into MauiProgram.cs.")

            # Verify Validate-Learning-Book.py catches missing screen image and missing PDF
            vlb_py = repo_root / "project-template/Scripts/Validate-Learning-Book.py"
            book_test_dir = tmp_path / "book_test_app"
            (book_test_dir / "Views").mkdir(parents=True)
            (book_test_dir / "Learning/Images").mkdir(parents=True)
            (book_test_dir / "Views/DashboardPage.xaml").write_text("<ContentPage />", encoding="utf-8")
            res_vlb = subprocess.run(
                [
                    sys.executable,
                    str(vlb_py),
                    "--html",
                    str(book_test_dir / "Learning/MAUI-Learning-Book.html"),
                    "--pdf",
                    str(book_test_dir / "Learning/MAUI-Learning-Book.pdf"),
                    "--report",
                    str(book_test_dir / "Learning/MAUI-Learning-Book.validation.json"),
                    "--project-root",
                    str(book_test_dir),
                ],
                capture_output=True,
                text=True,
            )
            if res_vlb.returncode == 0 or "DashboardPage" not in (res_vlb.stdout + res_vlb.stderr):
                errors.append(f"Validate-Learning-Book.py did not fail on missing screen image for DashboardPage: {res_vlb.stdout} {res_vlb.stderr}")

            # 5. Verify Ensure-Test-Project.py & Validate-Tests.py (TFM injection, testManagementMode override, includeTests=false)
            ensure_test_py = repo_root / "project-template/Scripts/Ensure-Test-Project.py"
            val_test_py = repo_root / "project-template/Scripts/Validate-Tests.py"
            t_app_dir = tmp_path / "test_prov_app"
            (t_app_dir / ".agents").mkdir(parents=True)
            (t_app_dir / "LearnStylesMaui").mkdir(parents=True)
            (t_app_dir / "LearnStylesMaui/LearnStylesMaui.csproj").write_text(
                '<Project Sdk="Microsoft.NET.Sdk">\n  <PropertyGroup>\n    <TargetFrameworks>net10.0-android;net10.0-windows10.0.19041.0</TargetFrameworks>\n    <OutputType>Exe</OutputType>\n    <UseMaui>true</UseMaui>\n  </PropertyGroup>\n</Project>\n',
                encoding="utf-8",
            )
            # In MAXIMIZE CODE GENERATED (studentCapabilityMode=false), even if testManagementMode="student", effective writer must be "agent"
            (t_app_dir / ".agents/MAUI-Agent-Mode.json").write_text(
                '{"studentCapabilityMode": false, "includeTests": true, "testManagementMode": "student"}',
                encoding="utf-8",
            )
            res_etp = subprocess.run([sys.executable, str(ensure_test_py), "--project-root", str(t_app_dir), "--offline"], capture_output=True, text=True)
            if res_etp.returncode != 0 or "effective writer: agent" not in res_etp.stdout:
                errors.append(f"Ensure-Test-Project.py failed or did not override testManagementMode to 'agent' when studentCapabilityMode=false: {res_etp.stdout}")
            updated_maui_csproj = (t_app_dir / "LearnStylesMaui/LearnStylesMaui.csproj").read_text(encoding="utf-8")
            if "<TargetFrameworks>net10.0;net10.0-android" not in updated_maui_csproj:
                errors.append(f"Ensure-Test-Project.py did not add plain net10.0 to <TargetFrameworks>: {updated_maui_csproj}")
            test_csproj_file = t_app_dir / "LearnStylesMaui.Tests/LearnStylesMaui.Tests.csproj"
            if not test_csproj_file.is_file():
                errors.append("Ensure-Test-Project.py did not create LearnStylesMaui.Tests.csproj!")
            else:
                test_csproj_txt = test_csproj_file.read_text(encoding="utf-8")
                if 'Include="xunit.v3"' not in test_csproj_txt or "<OutputType>Exe</OutputType>" not in test_csproj_txt:
                    errors.append(f"Ensure-Test-Project.py did not provision xunit.v3 with OutputType=Exe: {test_csproj_txt}")
            if not (t_app_dir / "Learning/Test-Documentation.md").is_file():
                errors.append("Ensure-Test-Project.py did not initialize Learning/Test-Documentation.md!")

            res_vt_pass = subprocess.run([sys.executable, str(val_test_py), "--project-root", str(t_app_dir), "--skip-dotnet-run"], capture_output=True, text=True)
            if res_vt_pass.returncode != 0 or "effective writer: agent" not in res_vt_pass.stdout:
                errors.append(f"Validate-Tests.py failed on valid provisioned test project: {res_vt_pass.stdout} {res_vt_pass.stderr}")

            # When includeTests=false, Validate-Tests.py must ignore testManagementMode and pass even if *.Tests.csproj is deleted
            shutil.rmtree(t_app_dir / "LearnStylesMaui.Tests")
            (t_app_dir / ".agents/MAUI-Agent-Mode.json").write_text(
                '{"studentCapabilityMode": true, "includeTests": false, "testManagementMode": "student"}',
                encoding="utf-8",
            )
            res_vt_disabled = subprocess.run([sys.executable, str(val_test_py), "--project-root", str(t_app_dir)], capture_output=True, text=True)
            if res_vt_disabled.returncode != 0 or "TESTS DISABLED" not in res_vt_disabled.stdout:
                errors.append(f"Validate-Tests.py did not skip when includeTests=false: {res_vt_disabled.stdout}")

            pwsh_exe = shutil.which("powershell.exe") or shutil.which("pwsh")
            if pwsh_exe:
                ensure_ps1 = repo_root / "project-template/Scripts/Ensure-Maui-DevFlow.ps1"
                res_devflow_ps = subprocess.run(
                    [pwsh_exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ensure_ps1), "-ProjectRoot", str(net10_dir), "-SkipCli", "-Offline"],
                    capture_output=True,
                    text=True,
                )
                if res_devflow_ps.returncode != 0:
                    errors.append(f"Ensure-Maui-DevFlow.ps1 failed with PowerShell flags: {res_devflow_ps.stdout} {res_devflow_ps.stderr}")

                res_devflow_posix_ps = subprocess.run(
                    [pwsh_exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ensure_ps1), "--project-root", str(net10_dir), "--skip-cli", "--offline", "--dry-run"],
                    capture_output=True,
                    text=True,
                )
                if res_devflow_posix_ps.returncode != 0:
                    errors.append(f"Ensure-Maui-DevFlow.ps1 failed with POSIX flags (--project-root / --skip-cli): {res_devflow_posix_ps.stdout} {res_devflow_posix_ps.stderr}")

                ensure_test_ps1 = repo_root / "project-template/Scripts/Ensure-Test-Project.ps1"
                val_test_ps1 = repo_root / "project-template/Scripts/Validate-Tests.ps1"
                res_etp_ps = subprocess.run(
                    [pwsh_exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ensure_test_ps1), "-ProjectRoot", str(net10_dir), "-Offline"],
                    capture_output=True,
                    text=True,
                )
                if res_etp_ps.returncode != 0:
                    errors.append(f"Ensure-Test-Project.ps1 failed via PowerShell: {res_etp_ps.stdout} {res_etp_ps.stderr}")

                res_vt_ps = subprocess.run(
                    [pwsh_exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(val_test_ps1), "-ProjectRoot", str(net10_dir), "-SkipDotnetRun"],
                    capture_output=True,
                    text=True,
                )
                if res_vt_ps.returncode != 0:
                    errors.append(f"Validate-Tests.ps1 failed via PowerShell (WindowsApps alias check): {res_vt_ps.stdout} {res_vt_ps.stderr}")

                res_valid_ps = subprocess.run(
                    [pwsh_exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(obsolete_ps1), "-ProjectRoot", str(net10_dir)],
                    capture_output=True,
                    text=True,
                )
                if res_valid_ps.returncode != 0:
                    errors.append(f"Validate-Maui-ObsoleteApis.ps1 failed on valid net10 project: {res_valid_ps.stdout}")

                res_leak_ps = subprocess.run(
                    [pwsh_exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(obsolete_ps1), "-ProjectRoot", str(leak_dir)],
                    capture_output=True,
                    text=True,
                )
                if res_leak_ps.returncode == 0 or "[RELEASE LEAK]" not in res_leak_ps.stdout:
                    errors.append("Validate-Maui-ObsoleteApis.ps1 did NOT catch != 'Debug' and #if !DEBUG bypasses!")

                # Verify SetProperty(ref...) soft-gate in PowerShell: unmastered -> warning + exit 0; Views/Controls ignored
                res_sp_ps = subprocess.run(
                    [pwsh_exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(obsolete_ps1), "-ProjectRoot", str(sp_dir)],
                    capture_output=True,
                    text=True,
                )
                if res_sp_ps.returncode != 0:
                    errors.append(f"Validate-Maui-ObsoleteApis.ps1 returned non-zero on SetProperty pedagogical warning: {res_sp_ps.stdout}")
                if "[PEDAGOGICAL WARNING] ViewModels/ExampleViewModel.cs:5 - SetProperty(ref...) detected." not in res_sp_ps.stdout:
                    errors.append(f"Validate-Maui-ObsoleteApis.ps1 did not emit expected SetProperty warning: {res_sp_ps.stdout}")
                if "CustomView.cs" in res_sp_ps.stdout or "BadgeControl.cs" in res_sp_ps.stdout:
                    errors.append("Validate-Maui-ObsoleteApis.ps1 did not skip Views/ and Controls/ for SetProperty check!")

                # Now mark INotifyPropertyChanged as Routine eligibility: Yes in Student-Mastery.md and verify warning is silenced
                mastered_text = default_mastery.replace(
                    "### INotifyPropertyChanged\n- Level: Not introduced\n- Theory evidence: None\n- Applied coding evidence: None\n- Evidence source: None\n- Routine eligibility: No",
                    "### INotifyPropertyChanged\n- Level: Can work independently\n- Theory evidence: Explained ref and SetProperty\n- Applied coding evidence: Implemented ViewModel properties\n- Evidence source: ViewModels/ExampleViewModel.cs\n- Routine eligibility: Yes",
                )
                (sp_dir / "Learning/Student-Mastery.md").write_text(mastered_text, encoding="utf-8")
                res_sp_mastered_ps = subprocess.run(
                    [pwsh_exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(obsolete_ps1), "-ProjectRoot", str(sp_dir)],
                    capture_output=True,
                    text=True,
                )
                if res_sp_mastered_ps.returncode != 0 or "[PEDAGOGICAL WARNING]" in res_sp_mastered_ps.stdout:
                    errors.append(f"Validate-Maui-ObsoleteApis.ps1 did not pass silently when SetProperty/ref is mastered: {res_sp_mastered_ps.stdout}")

        # 6. Cross-platform PDF export table regression test (no clipped columns, no broken method/column names)
        import importlib.util
        vlb_path = repo_root / "project-template/Scripts/Validate-Learning-Book.py"
        gen_pdf_path = repo_root / "project-template/Scripts/Generate-Learning-Book-Pdf.py"
        if importlib.util.find_spec("playwright") is not None and importlib.util.find_spec("markdown_it") is not None and importlib.util.find_spec("pygments") is not None:
            vlb_spec = importlib.util.spec_from_file_location("vlb_mod", vlb_path)
            vlb_mod = importlib.util.module_from_spec(vlb_spec)
            vlb_spec.loader.exec_module(vlb_mod)

            gen_spec = importlib.util.spec_from_file_location("gen_pdf_mod", gen_pdf_path)
            gen_mod = importlib.util.module_from_spec(gen_spec)
            gen_spec.loader.exec_module(gen_mod)

            pdf_eval_dir = tmp_path / "pdf_table_eval"
            pdf_eval_dir.mkdir(parents=True, exist_ok=True)

            # Negative case: clipped wide table + wrapped method/column name
            bad_html = pdf_eval_dir / "bad_table.html"
            bad_html.write_text(
                """<!DOCTYPE html><html lang="he" dir="rtl"><head><meta charset="UTF-8"><style>
                body { margin: 0; font-family: sans-serif; }
                table.wide { border-collapse: collapse; }
                table.wide th { white-space: nowrap; padding: 8px 16px; border: 1px solid #ccc; }
                table.narrow { width: 140px; table-layout: fixed; border-collapse: collapse; }
                table.narrow td, table.narrow th { word-break: break-all; border: 1px solid #ccc; padding: 4px; }
                </style></head><body>
                <table class="wide"><thead><tr>
                  <th>Col1_VeryLongHeaderName</th><th>Col2_VeryLongHeaderName</th><th>Col3_VeryLongHeaderName</th>
                  <th>Col4_VeryLongHeaderName</th><th>Col5_VeryLongHeaderName</th><th>Col6_VeryLongHeaderName</th>
                </tr></thead><tbody><tr><td>1</td><td>2</td><td>3</td><td>4</td><td>5</td><td>6</td></tr></tbody></table>
                <table class="narrow"><thead><tr><th>ColumnNameHeader</th><th>MethodName</th></tr></thead>
                <tbody><tr><td>CreatedAtUtc</td><td><code>LoadStudentsWithCoursesAsync()</code></td></tr></tbody></table>
                </body></html>""",
                encoding="utf-8",
            )
            bad_issues = vlb_mod.validate_html(bad_html)
            bad_kinds = {str(item.get("kind")) for item in bad_issues}
            if "table-column-clipped" not in bad_kinds:
                errors.append(f"Validate-Learning-Book.py did not catch clipped table columns at A4 width: {bad_issues}")
            if "table-identifier-wrapped" not in bad_kinds:
                errors.append(f"Validate-Learning-Book.py did not catch broken method/column names in table cells: {bad_issues}")

            # Positive case: wide 6-column table rendered by Generate-Learning-Book-Pdf.py MUST pass with 0 issues
            sample_md = """# בדיקת טבלאות בייצוא PDF

| # | מחלקה (`Class`) | שם הפעולה (`Method`) | שם העמודה (`Column`) | רכיב (`Component`) | תיאור קצר |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `StudentRepository` | `LoadStudentsWithCoursesAsync()` | `StudentId` | `Services/StudentRepository.cs` | טעינת תלמידים וקורסים |
| 2 | `ArchitectureSmokeTests` | `TestHarness_WhenInitialized_PassesSanityCheck()` | `CreatedAtUtc` | `Tests/ArchitectureSmokeTests.cs` | בדיקת שפיות ראשונית |
| 3 | `MapLocationService` | `CalculateRouteDistanceAsync()` | `CompletionStatus` | `Services/MapLocationService.cs` | חישוב מרחק בין נקודות |
"""
            missing_imgs: list[str] = []
            good_html_content = gen_mod.generate_html_document(sample_md, {"app_name": "TableEvalApp"}, pdf_eval_dir, missing_imgs)
            good_html = pdf_eval_dir / "good_table.html"
            good_html.write_text(good_html_content, encoding="utf-8")
            good_issues = vlb_mod.validate_html(good_html)
            if good_issues:
                errors.append(f"Generate-Learning-Book-Pdf.py produced table layout issues at A4 width: {good_issues}")

            # 7. Capture-Mockup-Blocks.py auto-viewport sizing + Clipping Guard regression test
            capture_py = repo_root / "project-template/Scripts/Capture-Mockup-Blocks.py"
            cap_dir = tmp_path / "capture_eval"
            cap_dir.mkdir(parents=True, exist_ok=True)
            wide_rtl_html = cap_dir / "WideFlow.html"
            wide_rtl_html.write_text(
                """<!doctype html><html lang="he" dir="rtl"><head><meta charset="utf-8"><style>
                * { box-sizing: border-box; }
                body { margin: 0; padding: 16px; background: #fff; font-family: sans-serif; }
                [data-guide-overview] { width: 820px; margin: 0 auto; padding: 16px; background: #f8fafc; }
                [data-guide-block] { width: 780px; margin: 8px auto; padding: 12px; border: 1px solid #6366f1; }
                </style></head><body>
                <main data-guide-overview><section data-guide-block="flow"><h2>תרשים זרימה רחב</h2></section></main>
                </body></html>""",
                encoding="utf-8",
            )
            auto_out = cap_dir / "auto_out"
            res_auto = subprocess.run(
                [sys.executable, str(capture_py), "--mockup", str(wide_rtl_html), "--screen", "WideFlow", "--output-dir", str(auto_out)],
                capture_output=True,
                text=True,
            )
            if res_auto.returncode != 0:
                errors.append(f"Capture-Mockup-Blocks.py failed auto-viewport sizing on wide RTL mockup: {res_auto.stdout} {res_auto.stderr}")
            else:
                snap_json = auto_out / "WideFlow-snapshots.json"
                if not snap_json.is_file():
                    errors.append("Capture-Mockup-Blocks.py did not write WideFlow-snapshots.json.")
                else:
                    snap_data = json.loads(snap_json.read_text(encoding="utf-8"))
                    vp = snap_data.get("viewport", {})
                    if not isinstance(vp, dict) or int(vp.get("width", 0)) < 884:
                        errors.append(f"Capture-Mockup-Blocks.py did not auto-expand viewport to scrollWidth + 64px (>= 884): {vp}")

            clip_out = cap_dir / "clip_out"
            res_clip = subprocess.run(
                [sys.executable, str(capture_py), "--mockup", str(wide_rtl_html), "--screen", "WideFlow", "--output-dir", str(clip_out), "--viewport-width", "430"],
                capture_output=True,
                text=True,
            )
            if res_clip.returncode == 0 or "Clipping guard failed" not in (res_clip.stdout + res_clip.stderr):
                errors.append(f"Capture-Mockup-Blocks.py Clipping Guard did not fail on overflowing RTL mockup: {res_clip.stdout} {res_clip.stderr}")
            if (clip_out / "WideFlow-overview.png").exists():
                errors.append("Capture-Mockup-Blocks.py saved a clipped WideFlow-overview.png despite Clipping Guard failure!")

            # 8. Dynamic PDF cover metadata regression test (no hardcoded SQLite / Repository / xUnit when absent, ignores *.Tests Fakes, derives H1 title)
            cover_dir = tmp_path / "cover_meta_eval"
            (cover_dir / "MauiAiApp/ViewModels").mkdir(parents=True, exist_ok=True)
            (cover_dir / "MauiAiApp/Views").mkdir(parents=True, exist_ok=True)
            (cover_dir / "MauiAiApp.Tests/Fakes").mkdir(parents=True, exist_ok=True)
            (cover_dir / "MauiAiApp/MauiAiApp.csproj").write_text(
                '<Project Sdk="Microsoft.NET.Sdk">\n'
                '  <PropertyGroup>\n'
                '    <TargetFrameworks>net10.0-android</TargetFrameworks>\n'
                '    <UseMaui>true</UseMaui>\n'
                '  </PropertyGroup>\n'
                '  <ItemGroup>\n'
                '    <PackageReference Include="Microsoft.Extensions.AI" Version="11.0.1" />\n'
                '    <PackageReference Include="Google.GenAI" Version="2.2.0" />\n'
                '  </ItemGroup>\n'
                '</Project>\n',
                encoding="utf-8",
            )
            (cover_dir / "MauiAiApp.Tests/MauiAiApp.Tests.csproj").write_text(
                '<Project Sdk="Microsoft.NET.Sdk">\n  <ItemGroup><PackageReference Include="xunit.v3" Version="4.0.3" /></ItemGroup>\n</Project>\n',
                encoding="utf-8",
            )
            (cover_dir / "MauiAiApp/ViewModels/ChatViewModel.cs").write_text("public class ChatViewModel {}\n", encoding="utf-8")
            (cover_dir / "MauiAiApp/Views/ChatPage.xaml").write_text("<ContentPage />\n", encoding="utf-8")
            # FakeService ONLY inside *.Tests MUST NOT cause app architecture to report Service Layer
            (cover_dir / "MauiAiApp.Tests/Fakes/FakeGeminiService.cs").write_text("public class FakeGeminiService {}\n", encoding="utf-8")
            detected = gen_mod.detect_project_info(cover_dir)
            cover_html = gen_mod.generate_html_document("# מדריך אפליקציית הבינה המלאכותית\n\nתוכן", detected, cover_dir, [])
            for forbidden_tok in ("SQLite", "Repository", "Service Layer", "C# 12"):
                if forbidden_tok in cover_html:
                    errors.append(f"Generate-Learning-Book-Pdf.py leaked '{forbidden_tok}' into cover page! Got: {detected}")
            for required_tok in ("מדריך אפליקציית הבינה המלאכותית", "MauiAiApp (.NET MAUI)", "C# 14", ".NET 10", "Microsoft.Extensions.AI", "Google Gemini AI (Google.GenAI)", "xUnit v3"):
                if required_tok not in cover_html:
                    errors.append(f"Generate-Learning-Book-Pdf.py missing dynamically detected '{required_tok}' on cover page! Got: {detected}")

            # 9. UTF-8 BOM regression test for Ensure-Maui-DevFlow.py
            bom_dir = tmp_path / "bom_devflow_eval"
            bom_dir.mkdir(parents=True, exist_ok=True)
            (bom_dir / "BomApp.csproj").write_text(
                '<Project Sdk="Microsoft.NET.Sdk">\n  <PropertyGroup>\n    <TargetFrameworks>net10.0-android</TargetFrameworks>\n    <UseMaui>true</UseMaui>\n  </PropertyGroup>\n</Project>\n',
                encoding="utf-8-sig",
            )
            bom_mp = bom_dir / "MauiProgram.cs"
            bom_mp.write_text(
                "using Microsoft.Extensions.Logging;\npublic static class MauiProgram {\n    public static MauiApp CreateMauiApp() {\n        var builder = MauiApp.CreateBuilder();\n        return builder.Build();\n    }\n}\n",
                encoding="utf-8-sig",
            )
            res_bom = subprocess.run([sys.executable, str(ensure_py), "--project-root", str(bom_dir), "--skip-cli", "--offline"], capture_output=True, text=True)
            if res_bom.returncode != 0:
                errors.append(f"Ensure-Maui-DevFlow.py failed on UTF-8 BOM MauiProgram.cs: {res_bom.stdout} {res_bom.stderr}")
            else:
                bom_out = bom_mp.read_text(encoding="utf-8")
                if "\ufeff" in bom_out:
                    errors.append("Ensure-Maui-DevFlow.py left a UTF-8 BOM (\\uFEFF) inside MauiProgram.cs!")

            # 10. Audit-DI regression test (RegisterServices/RegisterViewModels extensions + static class / Exception exclusion)
            pwsh_bin = shutil.which("powershell.exe") or shutil.which("pwsh")
            if pwsh_bin:
                di_dir = tmp_path / "di_ext_eval"
                (di_dir / "Services").mkdir(parents=True, exist_ok=True)
                (di_dir / "ViewModels").mkdir(parents=True, exist_ok=True)
                (di_dir / "Extensions").mkdir(parents=True, exist_ok=True)
                (di_dir / "MauiProgram.cs").write_text(
                    "public static class MauiProgram {\n    public static MauiApp CreateMauiApp() {\n        var builder = MauiApp.CreateBuilder();\n        builder.RegisterServices().RegisterViewModels();\n        return builder.Build();\n    }\n}\n",
                    encoding="utf-8",
                )
                (di_dir / "Extensions/MauiAppBuilderExtensions.cs").write_text(
                    "public static class MauiAppBuilderExtensions {\n    public static MauiAppBuilder RegisterServices(this MauiAppBuilder builder) {\n        builder.Services.AddSingleton<ChatService>();\n        return builder;\n    }\n    public static MauiAppBuilder RegisterViewModels(this MauiAppBuilder builder) {\n        builder.Services.AddTransient<ChatViewModel>();\n        return builder;\n    }\n}\n",
                    encoding="utf-8",
                )
                (di_dir / "Services/ChatService.cs").write_text("public class ChatService {}\n", encoding="utf-8")
                (di_dir / "Services/PromptHelper.cs").write_text("public static class PromptHelper {}\n", encoding="utf-8")
                (di_dir / "Services/AiProviderException.cs").write_text("public class AiProviderException : Exception {}\n", encoding="utf-8")
                (di_dir / "ViewModels/ChatViewModel.cs").write_text("public class ChatViewModel {}\n", encoding="utf-8")
                audit_di_ps1 = repo_root / "project-template/Scripts/Audit-DI.ps1"
                res_di = subprocess.run(
                    [pwsh_bin, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(audit_di_ps1), "-ProjectRoot", str(di_dir)],
                    capture_output=True,
                    text=True,
                )
                if res_di.returncode != 0:
                    errors.append(f"Audit-DI.ps1 failed on RegisterServices()/RegisterViewModels() + static/Exception exclusion: {res_di.stdout} {res_di.stderr}")

            # 11. UML/ERD single-page split prevention + clickable/valid links regression test
            uml_link_dir = tmp_path / "uml_link_eval"
            uml_link_dir.mkdir(parents=True, exist_ok=True)

            # Negative case: tall 1400px SVG diagram + unlinked bare URL + malformed link
            bad_uml_html = uml_link_dir / "bad_uml_links.html"
            bad_uml_html.write_text(
                """<!doctype html><html lang="he" dir="rtl"><head><meta charset="utf-8"></head><body>
                <div class="erd-diagram" style="height:1400px;width:500px;border:1px solid #000;">Tall ERD</div>
                <p>לרשימת המודלים העדכנית: https://ai.google.dev/gemini-api/docs/models</p>
                <p><a href="https://">broken</a></p>
                </body></html>""",
                encoding="utf-8",
            )
            bad_ul_issues = vlb_mod.validate_html(bad_uml_html)
            bad_ul_kinds = {str(i.get("kind")) for i in bad_ul_issues}
            for expected_kind in ("diagram-page-split-risk", "unlinked-bare-url", "invalid-link"):
                if expected_kind not in bad_ul_kinds:
                    errors.append(f"Validate-Learning-Book.py did not catch '{expected_kind}': {bad_ul_issues}")

            # Positive case: tall SVG diagram + bare URL in parentheses rendered by Generate-Learning-Book-Pdf.py -> 0 issues
            good_ul_md = (
                "# מדריך AiSettings ותרשים ERD\n\n"
                "במחלקה `AiSettings` ניתן לראות את רשימת המודלים העדכנית (https://ai.google.dev/gemini-api/docs/models).\n\n"
                '<div class="erd-diagram" style="height:1400px;width:500px;">ERD Diagram</div>\n'
            )
            good_ul_html_str = gen_mod.generate_html_document(good_ul_md, {"app_name": "AiSettingsApp"}, uml_link_dir, [])
            if 'href="https://ai.google.dev/gemini-api/docs/models"' not in good_ul_html_str:
                errors.append("Generate-Learning-Book-Pdf.py did not autolink bare URL inside parentheses cleanly!")
            good_ul_html = uml_link_dir / "good_uml_links.html"
            good_ul_html.write_text(good_ul_html_str, encoding="utf-8")
            good_ul_issues = vlb_mod.validate_html(good_ul_html)
            if good_ul_issues:
                errors.append(f"Generate-Learning-Book-Pdf.py failed UML/ERD single-page or link validation: {good_ul_issues}")

            # 12. Mermaid visual PNG rendering (no raw Mermaid in PDF) + Docs/MAUI-Learning-Book.pdf default output check
            mmd_eval_dir = tmp_path / "mermaid_pdf_eval"
            mmd_eval_dir.mkdir(parents=True, exist_ok=True)
            bad_mmd_html = mmd_eval_dir / "bad_mermaid.html"
            bad_mmd_html.write_text(
                '<!doctype html><html><body><div class="code-block"><div class="code-lang">MERMAID</div><pre>classDiagram\n  class Habit</pre></div></body></html>',
                encoding="utf-8",
            )
            bad_mmd_issues = vlb_mod.validate_html(bad_mmd_html)
            if "raw-mermaid-in-pdf" not in {str(i.get("kind")) for i in bad_mmd_issues}:
                errors.append(f"Validate-Learning-Book.py did not catch raw Mermaid code block in PDF HTML: {bad_mmd_issues}")

            good_mmd_md = "# תרשים מחלקות\n\n```mermaid\nclassDiagram\n  class TaskItem {\n    +int Id\n    +string Title\n  }\n```\n"
            good_mmd_html_str = gen_mod.generate_html_document(good_mmd_md, {"app_name": "MermaidApp"}, mmd_eval_dir, [])
            if "data:image/png;base64," not in good_mmd_html_str or "classDiagram" in good_mmd_html_str:
                errors.append("Generate-Learning-Book-Pdf.py did not convert Mermaid block into an embedded visual PNG image without raw Mermaid text!")
            good_mmd_html = mmd_eval_dir / "good_mermaid.html"
            good_mmd_html.write_text(good_mmd_html_str, encoding="utf-8")
            good_mmd_issues = vlb_mod.validate_html(good_mmd_html)
            if good_mmd_issues:
                errors.append(f"Generated Mermaid PNG HTML failed Validate-Learning-Book.py: {good_mmd_issues}")

            # 12b. Table over-shrunk & diagram aspect-ratio-risk + 4-swimlane diagram regression test
            v19_dir = tmp_path / "v19_eval"
            v19_dir.mkdir(parents=True, exist_ok=True)
            bad_v19_html = v19_dir / "bad_v19.html"
            bad_v19_html.write_text(
                '<!doctype html><html><body>'
                '<table style="zoom:0.65;"><thead><tr><th>ColA</th><th>ColB</th></tr></thead><tbody><tr><td>1</td><td>2</td></tr></tbody></table>'
                '<img alt="Architecture-UML.png" src="data:image/svg+xml;utf8,<svg xmlns=\'http://www.w3.org/2000/svg\' width=\'200\' height=\'600\'><rect width=\'200\' height=\'600\' fill=\'blue\'/></svg>" />'
                '</body></html>',
                encoding="utf-8",
            )
            bad_v19_kinds = {str(i.get("kind")) for i in vlb_mod.validate_html(bad_v19_html)}
            for expected_kind in ("table-over-shrunk", "diagram-aspect-ratio-risk"):
                if expected_kind not in bad_v19_kinds:
                    errors.append(f"Validate-Learning-Book.py did not catch '{expected_kind}': {bad_v19_kinds}")

            long_code_md = (
                "# בדיקת טבלאות עם ביטויי קוד ארוכים\n\n"
                "| שכבה | קובץ | רישום DI / שימוש |\n"
                "| :--- | :--- | :--- |\n"
                "| `Services` | `TaskService.cs` | `builder.Services.AddSingleton<ITaskService, TaskService>();` |\n"
                "| `Views` | `MainPage.xaml` | `Shell.Current.GoToAsync(\"///DetailsPage\");` |\n"
            )
            long_code_html = gen_mod.generate_html_document(
                long_code_md,
                {"app_name": "WrapApp", "footer_text": "Custom Course Footer 2026"},
                v19_dir,
                [],
            )
            if "Custom Course Footer 2026" not in long_code_html:
                errors.append("Generate-Learning-Book-Pdf.py did not inject custom footer_text into @page CSS.")
            good_v19_html = v19_dir / "good_v19.html"
            good_v19_html.write_text(long_code_html, encoding="utf-8")
            good_v19_issues = vlb_mod.validate_html(good_v19_html)
            if good_v19_issues:
                errors.append(f"Long multi-word code table failed Validate-Learning-Book.py (expected zoom >= 0.85): {good_v19_issues}")

            # 12c. Generate-Architecture-Diagrams.py ERD (1:1 shared PK/FK, junction vs 2-FK entity, self-ref FK, multi-width layout) + UML scanning regression test
            diag_eval_dir = tmp_path / "diag_v110_eval"
            (diag_eval_dir / "Models").mkdir(parents=True, exist_ok=True)
            (diag_eval_dir / "Services").mkdir(parents=True, exist_ok=True)
            (diag_eval_dir / "ViewModels").mkdir(parents=True, exist_ok=True)
            (diag_eval_dir / "Views").mkdir(parents=True, exist_ok=True)
            (diag_eval_dir / "Models/Teacher.cs").write_text(
                '[Table("Teachers")]\npublic class Teacher {\n  [PrimaryKey, AutoIncrement] public int Id { get; set; }\n  [NotNull] public string FullName { get; set; }\n  [Unique] public string Email { get; set; }\n  [OneToMany] public List<Course> Courses { get; set; }\n}\n',
                encoding="utf-8",
            )
            (diag_eval_dir / "Models/Course.cs").write_text(
                '[Table("Courses")]\npublic class Course {\n  [PrimaryKey, AutoIncrement] public int Id { get; set; }\n  [NotNull] public string Title { get; set; }\n  [ForeignKey(typeof(Teacher))] public int TeacherId { get; set; }\n  [ManyToOne] public Teacher Teacher { get; set; }\n  [ManyToMany(typeof(Enrollment))] public List<Student> Students { get; set; }\n}\n',
                encoding="utf-8",
            )
            (diag_eval_dir / "Models/Student.cs").write_text(
                '[Table("Students")]\npublic class Student {\n  [PrimaryKey, AutoIncrement] public int Id { get; set; }\n  [NotNull] public string FullName { get; set; }\n  [Unique] public string IdNumber { get; set; }\n  [ManyToMany(typeof(Enrollment))] public List<Course> Courses { get; set; }\n}\n',
                encoding="utf-8",
            )
            (diag_eval_dir / "Models/Enrollment.cs").write_text(
                '[Table("Enrollments")]\npublic class Enrollment {\n  [PrimaryKey, AutoIncrement] public int Id { get; set; }\n  [ForeignKey(typeof(Student))] public int StudentId { get; set; }\n  [ForeignKey(typeof(Course))] public int CourseId { get; set; }\n  public DateTime EnrolledAt { get; set; }\n}\n',
                encoding="utf-8",
            )
            (diag_eval_dir / "Models/StudentProfile.cs").write_text(
                '[Table("StudentProfiles")]\npublic class StudentProfile {\n  [PrimaryKey, ForeignKey(typeof(Student))] public int StudentId { get; set; }\n  public string Address { get; set; }\n  public string GuardianPhone { get; set; }\n  [OneToOne] public Student Student { get; set; }\n}\n',
                encoding="utf-8",
            )
            (diag_eval_dir / "Models/Lesson.cs").write_text(
                '[Table("Lessons")]\npublic class Lesson {\n  [PrimaryKey, AutoIncrement] public int Id { get; set; }\n  [NotNull] public string Topic { get; set; }\n  public DateTime ScheduledAt { get; set; }\n  [ForeignKey(typeof(Course))] public int CourseId { get; set; }\n  [ForeignKey(typeof(Teacher))] public int TeacherId { get; set; }\n}\n',
                encoding="utf-8",
            )
            (diag_eval_dir / "Models/Rating.cs").write_text(
                '[Table("Ratings")]\npublic class Rating {\n  [PrimaryKey, AutoIncrement] public int Id { get; set; }\n  [ForeignKey(typeof(Course))] public int CourseId { get; set; }\n  [ForeignKey(typeof(Student))] public int StudentId { get; set; }\n  public int Stars { get; set; }\n  [ManyToOne] public Course Course { get; set; }\n  [ManyToOne] public Student Student { get; set; }\n}\n',
                encoding="utf-8",
            )
            (diag_eval_dir / "Models/Category.cs").write_text(
                '[Table("Categories")]\npublic class Category {\n  [PrimaryKey, AutoIncrement] public int Id { get; set; }\n  [NotNull] public string Name { get; set; }\n  [ForeignKey(typeof(Category))] public int? ParentId { get; set; }\n}\n',
                encoding="utf-8",
            )
            (diag_eval_dir / "Services/IApiKeyService.cs").write_text(
                'public interface IApiKeyService {\n  Task<string?> GetKeyAsync();\n  Task SaveKeyAsync(string key);\n}\n',
                encoding="utf-8",
            )
            (diag_eval_dir / "ViewModels/BaseViewModel.cs").write_text(
                'public class BaseViewModel {\n  public bool IsLoading { get; set; }\n  protected void OnPropertyChanged(string name = "") {}\n}\n',
                encoding="utf-8",
            )
            (diag_eval_dir / "Views/TeachersPage.xaml").write_text("<ContentPage />\n", encoding="utf-8")
            diag_py = repo_root / "project-template/Scripts/Generate-Architecture-Diagrams.py"
            res_diag = subprocess.run([sys.executable, str(diag_py), "--project-root", str(diag_eval_dir)], capture_output=True, text=True)
            if res_diag.returncode != 0:
                errors.append(f"Generate-Architecture-Diagrams.py failed on ERD+Interface test project: {res_diag.stdout} {res_diag.stderr}")
            else:
                preview_html = (diag_eval_dir / "Learning/Diagrams/Architecture-Preview.html").read_text(encoding="utf-8")
                erd_mmd_text = (diag_eval_dir / "Learning/Diagrams/Architecture-ERD.mmd").read_text(encoding="utf-8")
                if "Task~string?~" in preview_html:
                    errors.append("Generate-Architecture-Diagrams.py leaked Mermaid tilde 'Task~string?~' into HTML UML!")
                if "GetKeyAsync" not in preview_html or "OnPropertyChanged" not in preview_html:
                    errors.append("Generate-Architecture-Diagrams.py missed interface methods or protected methods in UML!")
                # Deterministic ERD assertions: shared PK/FK 1:1, true junction vs 2-FK business entities (with and without [ManyToOne]), self-referencing FK
                if "int StudentId PK,FK" not in erd_mmd_text or 'Students ||--|| StudentProfiles : "StudentId (1:1)"' not in erd_mmd_text:
                    errors.append(f"Architecture-ERD.mmd did not emit PK,FK and ||--|| for 1:1 StudentProfile: {erd_mmd_text}")
                if 'Categories ||--o{ Categories : "ParentId (1:N)"' not in erd_mmd_text:
                    errors.append("Architecture-ERD.mmd missing self-referencing FK edge for Categories.ParentId!")
                if 'data-erd-pk="true" data-erd-fk-target="Student" data-erd-fk-col="StudentId" data-erd-fk-card="1:1"' not in preview_html or 'badge-pk-fk">PK/FK<' not in preview_html:
                    errors.append("Architecture-Preview.html did not emit combined PK/FK badge and 1:1 FK attributes for StudentProfile.StudentId!")
                if 'erd-card erd-amber" data-erd-entity="Enrollment"' not in preview_html:
                    errors.append("Architecture-Preview.html did not classify Enrollment as a Junction (erd-amber) table!")
                if 'erd-card erd-amber" data-erd-entity="Lesson"' in preview_html or 'erd-card erd-blue" data-erd-entity="Lesson"' not in preview_html:
                    errors.append("Architecture-Preview.html misclassified regular 2-FK entity Lesson as Junction instead of erd-blue (צד ה-N)!")
                if 'erd-card erd-amber" data-erd-entity="Rating"' in preview_html or 'erd-card erd-blue" data-erd-entity="Rating"' not in preview_html:
                    errors.append("Architecture-Preview.html misclassified regular 2-FK entity Rating (with [ManyToOne] navs + Stars column) as Junction instead of erd-blue!")
                if 'data-erd-fk-target="Category" data-erd-fk-col="ParentId"' not in preview_html:
                    errors.append("Architecture-Preview.html missing self-referencing FK attribute for Category.ParentId!")
                fk_target_count = len(re.findall(r'data-erd-fk-target="[^"]+"', preview_html))
                if fk_target_count != 9:
                    errors.append(f"Expected 9 ERD FK edges in Architecture-Preview.html, found {fk_target_count}.")

                # Multi-viewport (1440px, 1100px, 780px) SVG layout & zero-collision check
                try:
                    from playwright.sync_api import sync_playwright
                    preview_uri = (diag_eval_dir / "Learning/Diagrams/Architecture-Preview.html").resolve().as_uri()
                    with sync_playwright() as pw:
                        browser = pw.chromium.launch(headless=True)
                        for vp_w in (1440, 1100, 780):
                            pg = browser.new_page(viewport={"width": vp_w, "height": 960}, device_scale_factor=1)
                            pg.goto(preview_uri, wait_until="networkidle")
                            pg.evaluate("window.__drawErdLinks && window.__drawErdLinks()")
                            pg.wait_for_timeout(80)
                            layout_stats = pg.evaluate('''() => {
                                const stage = document.querySelector(".erd-stage");
                                const sRect = stage.getBoundingClientRect();
                                const cards = Array.from(stage.querySelectorAll(".erd-card")).map(c => {
                                    const r = c.getBoundingClientRect();
                                    return { entity: c.dataset.erdEntity, left: r.left - sRect.left, right: r.right - sRect.left, top: r.top - sRect.top, bottom: r.bottom - sRect.top };
                                });
                                const pills = Array.from(stage.querySelectorAll(".erd-pill-bg")).map(p => {
                                    const r = p.getBoundingClientRect();
                                    return { label: p.parentElement.dataset.erdPillLabel, left: r.left - sRect.left, right: r.right - sRect.left, top: r.top - sRect.top, bottom: r.bottom - sRect.top };
                                });
                                const edges = Array.from(stage.querySelectorAll(".erd-edge")).map(e => ({
                                    fk: e.dataset.erdEdgeFk,
                                    card: e.dataset.erdEdgeCard,
                                    self: e.classList.contains("erd-edge-self")
                                }));
                                const overlap = (a, b) => !(a.right <= b.left || a.left >= b.right || a.bottom <= b.top || a.top >= b.bottom);
                                const pillCollisions = [];
                                for (let i = 0; i < pills.length; i++)
                                    for (let j = i + 1; j < pills.length; j++)
                                        if (overlap(pills[i], pills[j])) pillCollisions.push([pills[i].label, pills[j].label]);
                                const cardCollisions = [];
                                for (const p of pills)
                                    for (const c of cards)
                                        if (overlap(p, c)) cardCollisions.push([p.label, c.entity]);
                                const oob = pills.filter(p => p.left < 0 || p.top < 0 || p.right > sRect.width + 1 || p.bottom > sRect.height + 1).map(p => p.label);
                                return {
                                    edgesCount: edges.length,
                                    hasOneToOne: edges.some(e => e.card === "1:1"),
                                    hasSelfLoop: edges.some(e => e.self),
                                    pillsCount: pills.length,
                                    pillCollisions,
                                    cardCollisions,
                                    oob
                                };
                            }''')
                            pg.close()
                            if layout_stats["edgesCount"] != 9 or not layout_stats["hasOneToOne"] or not layout_stats["hasSelfLoop"]:
                                errors.append(f"ERD SVG edges incomplete at width {vp_w}px: {layout_stats}")
                            if layout_stats["pillsCount"] != 9:
                                errors.append(f"ERD SVG pills count mismatch at width {vp_w}px: {layout_stats}")
                            if layout_stats["pillCollisions"]:
                                errors.append(f"ERD pill-to-pill collision at width {vp_w}px: {layout_stats['pillCollisions']}")
                            if layout_stats["cardCollisions"]:
                                errors.append(f"ERD pill-to-card collision at width {vp_w}px: {layout_stats['cardCollisions']}")
                            if layout_stats["oob"]:
                                errors.append(f"ERD pill out-of-bounds at width {vp_w}px: {layout_stats['oob']}")
                        browser.close()
                except Exception as exc:
                    errors.append(f"ERD Playwright multi-viewport check failed: {exc}")

                png_arts = (
                    "Learning/Images/Architecture-ERD.png",
                    "Learning/Images/Architecture-Overview.png",
                    "Learning/Images/Screen-Flow.png",
                    "Learning/Images/Architecture-UML.png",
                )
                for expected_art in ("Learning/Diagrams/Architecture-ERD.mmd",) + png_arts:
                    if not (diag_eval_dir / expected_art).is_file():
                        errors.append(f"Generate-Architecture-Diagrams.py did not generate expected artifact: {expected_art}")
                if all((diag_eval_dir / a).is_file() for a in png_arts):
                    png_hashes = {sha256_file(diag_eval_dir / a) for a in png_arts}
                    if len(png_hashes) != 4:
                        errors.append(f"Generate-Architecture-Diagrams.py produced duplicate PNG images across sections (unique hashes={len(png_hashes)}/4)!")

                # Verify non-Playwright Chrome CLI per-section fallback when a system browser is present
                diag_spec = importlib.util.spec_from_file_location("diag_mod_cli_eval", diag_py)
                diag_mod = importlib.util.module_from_spec(diag_spec)
                diag_spec.loader.exec_module(diag_mod)
                if diag_mod._find_chrome_cli():
                    cli_img_dir = diag_eval_dir / "Learning/Images-CLI"
                    cli_img_dir.mkdir(parents=True, exist_ok=True)
                    cli_saved = diag_mod.capture_diagram_images_chrome_cli(
                        diag_eval_dir / "Learning/Diagrams/Architecture-Preview.html",
                        cli_img_dir,
                    )
                    if len(cli_saved) != 4:
                        errors.append(f"Chrome CLI fallback did not produce all 4 per-section PNGs: {[p.name for p in cli_saved]}")
                    else:
                        cli_hashes = {sha256_file(p) for p in cli_saved}
                        if len(cli_hashes) != 4:
                            errors.append(f"Chrome CLI fallback produced duplicate PNGs across sections (unique hashes={len(cli_hashes)}/4)!")
                        erd_cli_bytes = (cli_img_dir / "Architecture-ERD.png").read_bytes()
                        if len(erd_cli_bytes) >= 24 and erd_cli_bytes[:8] == b"\x89PNG\r\n\x1a\n":
                            import struct as _struct
                            erd_w, erd_h = _struct.unpack(">II", erd_cli_bytes[16:24])
                            if erd_h <= 1800:
                                errors.append(f"Chrome CLI fallback Architecture-ERD.png height ({erd_w}x{erd_h}) looks truncated instead of full isolated ERD section!")

            # 12d. Export-Docs-Pdfs.py cross-platform individual guide & HTML diagram PDF+HTML export regression test
            exp_eval_dir = tmp_path / "export_v113_eval"
            (exp_eval_dir / "Learning/Guides").mkdir(parents=True, exist_ok=True)
            (exp_eval_dir / "Learning/Diagrams").mkdir(parents=True, exist_ok=True)
            maui_app_dir = exp_eval_dir / "SampleApp"
            maui_app_dir.mkdir(parents=True, exist_ok=True)
            (maui_app_dir / "SampleApp.csproj").write_text(
                '<Project Sdk="Microsoft.NET.Sdk">\n  <PropertyGroup>\n    <UseMaui>true</UseMaui>\n    <TargetFrameworks>net10.0-android;net10.0-windows10.0.19041.0</TargetFrameworks>\n  </PropertyGroup>\n  <ItemGroup>\n    <PackageReference Include="sqlite-net-pcl" Version="1.9.172" />\n  </ItemGroup>\n</Project>\n',
                encoding="utf-8",
            )
            (exp_eval_dir / "Learning/Guides/01-Sample-Guide.md").write_text(
                "# מדריך לדוגמה\n\n"
                "ראו גם [מדריך המשך](02-Next-Guide.md) וגם [תרשים ארכיטקטורה](../Diagrams/Sample-Diagram.html).\n\n"
                "| שכבה | קובץ | קריאה |\n"
                "| :--- | :--- | :--- |\n"
                "| `Services` | `DataService.cs` | `builder.Services.AddSingleton<IDataService, DataService>();` |\n\n"
                "```csharp\n// [NEW-START]\npublic Task SaveAsync() => Task.CompletedTask;\n// [NEW-END]\n```\n\n"
                "```mermaid\nclassDiagram\n  class Sample\n```\n",
                encoding="utf-8",
            )
            (exp_eval_dir / "Learning/Guides/02-Next-Guide.md").write_text(
                "# מדריך המשך\n\nתוכן קצר למדריך המשך.\n",
                encoding="utf-8",
            )
            (exp_eval_dir / "Learning/Diagrams/Sample-Diagram.html").write_text(
                '<!doctype html><html lang="he" dir="rtl"><head><meta charset="utf-8"><title>Sample</title></head>'
                '<body><div style="width:900px;height:400px;background:#f8fafc;border:1px solid #cbd5e1;padding:24px;"><h1>תרשים לדוגמה</h1></div></body></html>',
                encoding="utf-8",
            )
            exp_py = repo_root / "project-template/Scripts/Export-Docs-Pdfs.py"
            res_exp = subprocess.run([sys.executable, str(exp_py), "--project-root", str(exp_eval_dir)], capture_output=True, text=True)
            if res_exp.returncode != 0:
                errors.append(f"Export-Docs-Pdfs.py failed on sample project: {res_exp.stdout} {res_exp.stderr}")
            else:
                for expected_pdf in (
                    "SampleApp/Docs/Guides/01-Sample-Guide.pdf",
                    "SampleApp/Docs/Guides/02-Next-Guide.pdf",
                    "SampleApp/Docs/Diagrams/Sample-Diagram.pdf",
                ):
                    pdf_p = exp_eval_dir / expected_pdf
                    if not pdf_p.is_file() or pdf_p.stat().st_size < 1000:
                        errors.append(f"Export-Docs-Pdfs.py did not produce valid PDF: {expected_pdf}")
                for expected_html in (
                    "SampleApp/Docs/Guides/01-Sample-Guide.html",
                    "SampleApp/Docs/Guides/02-Next-Guide.html",
                    "SampleApp/Docs/Diagrams/Sample-Diagram.html",
                ):
                    html_p = exp_eval_dir / expected_html
                    if not html_p.is_file() or html_p.stat().st_size < 100:
                        errors.append(f"Export-Docs-Pdfs.py did not produce valid HTML: {expected_html}")
                g1_html = (exp_eval_dir / "SampleApp/Docs/Guides/01-Sample-Guide.html").read_text(encoding="utf-8")
                if 'href="./02-Next-Guide.html"' not in g1_html or 'href="../Diagrams/Sample-Diagram.html"' not in g1_html:
                    errors.append("Export-Docs-Pdfs.py did not rewrite internal .md/diagram links to relative Docs/ .html targets!")
                if 'href="02-Next-Guide.md"' in g1_html:
                    errors.append("Export-Docs-Pdfs.py leaked raw .md href into rendered HTML!")
                if 'class="code-hl-legend"' not in g1_html or 'class="hl-added"' not in g1_html:
                    errors.append("Export-Docs-Pdfs.py did not render .code-hl-legend and .hl-added for [NEW-START]/[NEW-END] block!")
                if "[NEW-START]" in g1_html or "[NEW-END]" in g1_html:
                    errors.append("Export-Docs-Pdfs.py leaked raw [NEW-START]/[NEW-END] markers into rendered HTML!")
                if re.search(r'<pre><code[^>]*>\s*<div class="code-block"', g1_html):
                    errors.append("Export-Docs-Pdfs.py emitted redundant <pre><code> wrapper around .code-block!")

                # Also verify Generate-Learning-Book-Pdf.py handles [NEW-START]/[NEW-END] and emits clean .code-block wrappers
                book_hl_html = gen_mod.generate_html_document(
                    "# מדריך\n\n```xml\n<!-- [NEW-START] -->\n<Label Text=\"Hello\" />\n<!-- [NEW-END] -->\n```\n",
                    {"app_name": "SampleApp"},
                    exp_eval_dir / "Learning",
                    [],
                )
                if 'class="code-hl-legend"' not in book_hl_html or 'class="hl-added"' not in book_hl_html:
                    errors.append("Generate-Learning-Book-Pdf.py did not render .code-hl-legend and .hl-added for [NEW-START]/[NEW-END] block!")
                if "[NEW-START]" in book_hl_html or "[NEW-END]" in book_hl_html:
                    errors.append("Generate-Learning-Book-Pdf.py leaked raw [NEW-START]/[NEW-END] markers into rendered HTML!")
                if re.search(r'<pre><code[^>]*>\s*<div class="code-block"', book_hl_html):
                    errors.append("Generate-Learning-Book-Pdf.py emitted redundant <pre><code> wrapper around .code-block!")

                # Verify Validate-Learning-Book.py internal link checker accepts valid Docs/ links and catches all bad link classes
                vlb_mod_spec = importlib.util.spec_from_file_location("vlb_link_check", repo_root / "project-template/Scripts/Validate-Learning-Book.py")
                vlb_mod = importlib.util.module_from_spec(vlb_mod_spec)
                vlb_mod_spec.loader.exec_module(vlb_mod)
                good_internal_issues = vlb_mod.validate_internal_doc_links(
                    exp_eval_dir / "SampleApp/Docs",
                    exp_eval_dir / "SampleApp/Docs/Guides/01-Sample-Guide.html",
                    exp_eval_dir / "SampleApp/Docs/Guides/01-Sample-Guide.pdf",
                )
                if good_internal_issues:
                    errors.append(f"Validate-Learning-Book.py flagged valid rewritten Docs/ internal links: {good_internal_issues}")

                bad_links_html = exp_eval_dir / "SampleApp/Docs/Guides/bad-links.html"
                bad_links_html.write_text(
                    '<html><body>'
                    '<a href="02-Next-Guide.md">md</a>'
                    '<a href="../Learning/Guides/01-Sample-Guide.md">learning</a>'
                    '<a href="file:///C:/temp/other.pdf">abs</a>'
                    '<a href="./missing-guide.pdf">missing</a>'
                    '</body></html>',
                    encoding="utf-8",
                )
                bad_internal_issues = vlb_mod.validate_internal_doc_links(None, bad_links_html, bad_links_html.with_suffix(".pdf"))
                bad_internal_kinds = {i.get("kind") for i in bad_internal_issues}
                for req_kind in ("internal-md-link", "old-learning-link", "absolute-file-link", "broken-internal-link"):
                    if req_kind not in bad_internal_kinds:
                        errors.append(f"Validate-Learning-Book.py did not catch '{req_kind}': {bad_internal_issues}")
                bad_links_html.unlink()

            # 12e. Validate-Packages.py, blocking-async scoped allowlist, and Bagrut cross-check regression test (v1.12.0)
            v112_dir = tmp_path / "v112_eval"
            val_pkg_py = repo_root / "project-template/Scripts/Validate-Packages.py"

            # (a) Clean project with sqlite-net-pcl, Microsoft.Data.Sqlite, CommunityToolkit.Maui, and CommunityToolkit.Mvvm + WeakReferenceMessenger -> PASS
            pkg_ok_dir = v112_dir / "pkg_ok"
            pkg_ok_dir.mkdir(parents=True, exist_ok=True)
            (pkg_ok_dir / "OkApp.csproj").write_text(
                '<Project Sdk="Microsoft.NET.Sdk"><ItemGroup>'
                '<PackageReference Include="sqlite-net-pcl" Version="1.11.285" />'
                '<PackageReference Include="Microsoft.Data.Sqlite" Version="9.0.0" />'
                '<PackageReference Include="CommunityToolkit.Maui" Version="11.0.0" />'
                '<PackageReference Include="CommunityToolkit.Mvvm" Version="8.4.0" />'
                '</ItemGroup></Project>\n',
                encoding="utf-8",
            )
            (pkg_ok_dir / "MessengerUsage.cs").write_text(
                "using CommunityToolkit.Mvvm.Messaging;\npublic class MessengerUsage { public void Send() => WeakReferenceMessenger.Default.Send(new object()); }\n",
                encoding="utf-8",
            )
            res_pkg_ok = subprocess.run([sys.executable, str(val_pkg_py), "--project-root", str(pkg_ok_dir)], capture_output=True, text=True)
            if res_pkg_ok.returncode != 0:
                errors.append(f"Validate-Packages.py rejected approved packages (Microsoft.Data.Sqlite / WeakReferenceMessenger): {res_pkg_ok.stdout} {res_pkg_ok.stderr}")

            # (b) Denied project with EF Core, Dapper, and bare CommunityToolkit.Mvvm (no WeakReferenceMessenger) -> FAIL
            pkg_bad_dir = v112_dir / "pkg_bad"
            pkg_bad_dir.mkdir(parents=True, exist_ok=True)
            (pkg_bad_dir / "BadApp.csproj").write_text(
                '<Project Sdk="Microsoft.NET.Sdk"><ItemGroup>'
                '<PackageReference Include="Microsoft.EntityFrameworkCore.Sqlite" Version="9.0.0" />'
                '<PackageReference Include="Dapper" Version="2.1.35" />'
                '<PackageReference Include="CommunityToolkit.Mvvm" Version="8.4.0" />'
                '</ItemGroup></Project>\n',
                encoding="utf-8",
            )
            res_pkg_bad = subprocess.run([sys.executable, str(val_pkg_py), "--project-root", str(pkg_bad_dir)], capture_output=True, text=True)
            if res_pkg_bad.returncode == 0 or "Microsoft.EntityFrameworkCore.Sqlite" not in res_pkg_bad.stdout or "Dapper" not in res_pkg_bad.stdout or "CommunityToolkit.Mvvm" not in res_pkg_bad.stdout:
                errors.append(f"Validate-Packages.py failed to catch EF Core / Dapper / bare CommunityToolkit.Mvvm: {res_pkg_bad.stdout}")

            # (c) Validate-Maui-ObsoleteApis: allow-blocking-async is scoped (never bypasses API key), no false positive on quiz.Result
            async_dir = v112_dir / "async_check"
            async_dir.mkdir(parents=True, exist_ok=True)
            (async_dir / "CleanQuiz.cs").write_text(
                "public class CleanQuiz {\n"
                "  public string Check(Quiz q) => q.Result;\n"
                "  public void Ok() { _svc.RunAsync().Wait(); // maui-validator: allow-blocking-async\n  }\n"
                "}\n",
                encoding="utf-8",
            )
            async_leak_dir = v112_dir / "async_leak"
            async_leak_dir.mkdir(parents=True, exist_ok=True)
            (async_leak_dir / "BadCode.cs").write_text(
                'public class BadCode {\n'
                '  private const string Key = "AIzaSyA123456789012345678901234567890123"; // maui-validator: allow-blocking-async\n'
                '  public object Get() => _svc.GetItemsAsync().Result;\n'
                '}\n',
                encoding="utf-8",
            )
            if os.name == "nt":
                pwsh_bin_v112 = shutil.which("powershell.exe") or shutil.which("pwsh")
                if pwsh_bin_v112:
                    r_ok = subprocess.run([pwsh_bin_v112, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(obsolete_ps1), "-ProjectRoot", str(async_dir)], capture_output=True, text=True)
                    if r_ok.returncode != 0:
                        errors.append(f"Validate-Maui-ObsoleteApis.ps1 falsely flagged quiz.Result or allow-blocking-async: {r_ok.stdout}")
                    r_bad = subprocess.run([pwsh_bin_v112, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(obsolete_ps1), "-ProjectRoot", str(async_leak_dir)], capture_output=True, text=True)
                    if r_bad.returncode == 0 or "Hardcoded AI Provider API Key" not in r_bad.stdout or "Blocking async" not in r_bad.stdout:
                        errors.append(f"Validate-Maui-ObsoleteApis.ps1 missed API key bypass or *Async().Result: {r_bad.stdout}")
            elif Path("/bin/bash").exists():
                r_ok = subprocess.run(["/bin/bash", str(obsolete_sh), str(async_dir)], capture_output=True, text=True)
                if r_ok.returncode != 0:
                    errors.append(f"Validate-Maui-ObsoleteApis.sh falsely flagged quiz.Result or allow-blocking-async: {r_ok.stdout}")
                r_bad = subprocess.run(["/bin/bash", str(obsolete_sh), str(async_leak_dir)], capture_output=True, text=True)
                if r_bad.returncode == 0 or "Hardcoded AI Provider API Key" not in r_bad.stdout or "Blocking async" not in r_bad.stdout:
                    errors.append(f"Validate-Maui-ObsoleteApis.sh missed API key bypass or *Async().Result: {r_bad.stdout}")

            # (d) Validate-Bagrut-Compliance.py cross-check: missing file fails under --submission-ready, Microsoft.Data.Sqlite satisfies DB-Local
            bag_dir = v112_dir / "bagrut_check"
            (bag_dir / "Learning").mkdir(parents=True, exist_ok=True)
            (bag_dir / "Services").mkdir(parents=True, exist_ok=True)
            (bag_dir / "Services/LocalDbService.cs").write_text("using Microsoft.Data.Sqlite;\npublic class LocalDbService { SqliteConnection _c; }\n", encoding="utf-8")
            (bag_dir / "Learning/AI-And-External-Code-Attribution.md").write_text("# Attribution\n", encoding="utf-8")
            tpl_bag = (repo_root / "project-template/Learning/Bagrut-Compliance.md").read_text(encoding="utf-8")
            # Mark DB-Local IMPLEMENTED with a non-existent file to verify CROSS-CHECK triggers
            bad_bag = tpl_bag.replace("| `DB-Local` | [x] | `PLANNED` | SQLite", "| `DB-Local` | [x] | `IMPLEMENTED` | MissingDbFile.cs")
            if bad_bag != tpl_bag:
                (bag_dir / "Learning/Bagrut-Compliance.md").write_text(bad_bag, encoding="utf-8")
                bag_py = repo_root / "project-template/Scripts/Validate-Bagrut-Compliance.py"
                r_bag = subprocess.run([sys.executable, str(bag_py), "--project-root", str(bag_dir), "--submission-ready"], capture_output=True, text=True)
                if r_bag.returncode == 0 or "[CROSS-CHECK]" not in (r_bag.stdout + r_bag.stderr):
                    errors.append(f"Validate-Bagrut-Compliance.py did not flag missing IMPLEMENTED file under --submission-ready: {r_bag.stdout}")

            # (e) Validate-Maui-Version: warn when SQLitePCLRaw.bundle_green appears alongside sqlite-net-pcl >= 1.11.0
            ver_warn_dir = v112_dir / "bundle_green_warn"
            ver_warn_dir.mkdir(parents=True, exist_ok=True)
            (ver_warn_dir / "App.csproj").write_text(
                '<Project Sdk="Microsoft.NET.Sdk">\n  <PropertyGroup><TargetFrameworks>net10.0-android</TargetFrameworks></PropertyGroup>\n'
                '  <ItemGroup>\n'
                '    <PackageReference Include="sqlite-net-pcl" Version="99.0.0" />\n'
                '    <PackageReference Include="SQLitePCLRaw.bundle_green" Version="2.1.11" />\n'
                '  </ItemGroup>\n</Project>\n',
                encoding="utf-8",
            )
            ver_clean_dir = v112_dir / "bundle_green_clean"
            ver_clean_dir.mkdir(parents=True, exist_ok=True)
            (ver_clean_dir / "App.csproj").write_text(
                '<Project Sdk="Microsoft.NET.Sdk">\n  <PropertyGroup><TargetFrameworks>net10.0-android</TargetFrameworks></PropertyGroup>\n'
                '  <ItemGroup>\n'
                '    <PackageReference Include="sqlite-net-pcl" Version="99.0.0" />\n'
                '  </ItemGroup>\n</Project>\n',
                encoding="utf-8",
            )
            ver_ps1 = repo_root / "project-template/Scripts/Validate-Maui-Version.ps1"
            ver_sh = repo_root / "project-template/Scripts/Validate-Maui-Version.sh"
            if os.name == "nt":
                pwsh_bin_ver = shutil.which("powershell.exe") or shutil.which("pwsh")
                if pwsh_bin_ver:
                    r_vw = subprocess.run([pwsh_bin_ver, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ver_ps1), "-ProjectRoot", str(ver_warn_dir), "-Offline"], capture_output=True, text=True)
                    if r_vw.returncode != 0 or "[REDUNDANT NUGET WARNING]" not in r_vw.stdout:
                        errors.append(f"Validate-Maui-Version.ps1 did not emit [REDUNDANT NUGET WARNING] (exit 0) for SQLitePCLRaw.bundle_green: rc={r_vw.returncode} {r_vw.stdout}")
                    r_vc = subprocess.run([pwsh_bin_ver, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ver_ps1), "-ProjectRoot", str(ver_clean_dir), "-Offline"], capture_output=True, text=True)
                    if r_vc.returncode != 0 or "[REDUNDANT NUGET WARNING]" in r_vc.stdout:
                        errors.append(f"Validate-Maui-Version.ps1 falsely warned when SQLitePCLRaw.bundle_green was absent: {r_vc.stdout}")
            elif Path("/bin/bash").exists():
                r_vw = subprocess.run(["/bin/bash", str(ver_sh), str(ver_warn_dir)], capture_output=True, text=True)
                if r_vw.returncode != 0 or "[REDUNDANT NUGET WARNING]" not in r_vw.stdout:
                    errors.append(f"Validate-Maui-Version.sh did not emit [REDUNDANT NUGET WARNING] (exit 0) for SQLitePCLRaw.bundle_green: rc={r_vw.returncode} {r_vw.stdout}")
                r_vc = subprocess.run(["/bin/bash", str(ver_sh), str(ver_clean_dir)], capture_output=True, text=True)
                if r_vc.returncode != 0 or "[REDUNDANT NUGET WARNING]" in r_vc.stdout:
                    errors.append(f"Validate-Maui-Version.sh falsely warned when SQLitePCLRaw.bundle_green was absent: {r_vc.stdout}")

        # 13. Install & Upgrade version-tracking regression test (.agents/skills/.installed-version + MAJOR warning)
        pkg_ver = (repo_root / "VERSION").read_text(encoding="utf-8-sig").strip()
        upg_dir = tmp_path / "upgrade_version_eval"
        upg_dir.mkdir(parents=True, exist_ok=True)
        ver_marker = upg_dir / ".agents/skills/.installed-version"

        def run_installer(upgrade: bool) -> subprocess.CompletedProcess[str] | None:
            if os.name == "nt":
                pwsh_bin = shutil.which("powershell.exe") or shutil.which("pwsh")
                if not pwsh_bin:
                    return None
                cmd = [
                    pwsh_bin, "-NoProfile", "-ExecutionPolicy", "Bypass",
                    "-File", str(repo_root / "scripts/Install-Skill.ps1"),
                    "-Target", "Project", "-ProjectPath", str(upg_dir), "-SkipDevFlow",
                ]
                if upgrade:
                    cmd.append("-Upgrade")
                return subprocess.run(cmd, capture_output=True, text=True)
            else:
                bash_bin = shutil.which("bash")
                if not bash_bin:
                    return None
                cmd = [
                    bash_bin, str(repo_root / "scripts/Install-Skill.sh"),
                    "Project", str(upg_dir), "--skip-devflow",
                ]
                if upgrade:
                    cmd.append("--upgrade")
                return subprocess.run(cmd, capture_output=True, text=True)

        res_inst = run_installer(upgrade=False)
        if res_inst is not None:
            if res_inst.returncode != 0:
                errors.append(f"Install-Skill fresh install failed: {res_inst.stdout} {res_inst.stderr}")
            elif not ver_marker.is_file() or ver_marker.read_text(encoding="utf-8").strip() != pkg_ver:
                errors.append(f"Install-Skill did not record '{pkg_ver}' in .agents/skills/.installed-version.")
            else:
                # Minor upgrade: 1.5.9 -> pkg_ver (no MAJOR warning)
                ver_marker.write_text("1.5.9\n", encoding="utf-8")
                res_minor = run_installer(upgrade=True)
                if res_minor is None or res_minor.returncode != 0:
                    errors.append(f"Install-Skill minor upgrade failed: {res_minor.stdout if res_minor else ''}")
                else:
                    minor_out = res_minor.stdout + res_minor.stderr
                    if f"v1.5.9 -> v{pkg_ver}" not in minor_out:
                        errors.append(f"Install-Skill minor upgrade missing 'v1.5.9 -> v{pkg_ver}' banner: {minor_out}")
                    if "[MAJOR UPGRADE WARNING]" in minor_out:
                        errors.append("Install-Skill emitted unexpected [MAJOR UPGRADE WARNING] on a minor upgrade (1.5.9 -> 1.6.0).")

                # Major upgrade: 0.9.0 -> pkg_ver (MUST emit MAJOR warning)
                ver_marker.write_text("0.9.0\n", encoding="utf-8")
                res_major = run_installer(upgrade=True)
                if res_major is None or res_major.returncode != 0:
                    errors.append(f"Install-Skill major upgrade failed: {res_major.stdout if res_major else ''}")
                else:
                    major_out = res_major.stdout + res_major.stderr
                    if f"v0.9.0 -> v{pkg_ver}" not in major_out or "[MAJOR UPGRADE WARNING]" not in major_out:
                        errors.append(f"Install-Skill major upgrade did not emit expected transition + [MAJOR UPGRADE WARNING]: {major_out}")

        # 14. Release ZIP builder regression test (excludes evals/ and Set-Maui-Agent-Mode.*, valid sha256 + release notes)
        import zipfile
        zip_out_dir = tmp_path / "dist_eval"
        res_zip = subprocess.run(
            [sys.executable, str(repo_root / "scripts/Build-Release-Zip.py"), "--root", str(repo_root), "--output-dir", str(zip_out_dir)],
            capture_output=True,
            text=True,
        )
        if res_zip.returncode != 0:
            errors.append(f"Build-Release-Zip.py failed: {res_zip.stdout} {res_zip.stderr}")
        else:
            zip_file = zip_out_dir / f"maui-k12-baton-workflow-v{pkg_ver}.zip"
            sha_file = zip_out_dir / f"maui-k12-baton-workflow-v{pkg_ver}.zip.sha256"
            notes_file = zip_out_dir / f"release-notes-v{pkg_ver}.md"
            if not zip_file.is_file() or not sha_file.is_file() or not notes_file.is_file():
                errors.append("Build-Release-Zip.py did not produce expected .zip, .sha256, and release-notes .md files.")
            else:
                with zipfile.ZipFile(zip_file, "r") as zf:
                    names = zf.namelist()
                forbidden_zip = [n for n in names if "/evals/" in n or "/tests/" in n or "Set-Maui-Agent-Mode." in n or "__pycache__" in n]
                if forbidden_zip:
                    errors.append(f"Build-Release-Zip.py leaked excluded files into release ZIP: {forbidden_zip}")
                expected_sha = sha256_file(zip_file)
                if not sha_file.read_text(encoding="utf-8").startswith(expected_sha):
                    errors.append("Build-Release-Zip.py SHA-256 checksum does not match generated ZIP file.")
                notes_content = notes_file.read_text(encoding="utf-8")
                if f"## [{pkg_ver}]" not in notes_content or "### Teacher Upgrade Action" not in notes_content:
                    errors.append("Build-Release-Zip.py extracted release notes missing version heading or Teacher Upgrade Action.")
            comp_zip = zip_out_dir / f"maui-step-guide-author-v{pkg_ver}.zip"
            comp_sha = zip_out_dir / f"maui-step-guide-author-v{pkg_ver}.zip.sha256"
            if not comp_zip.is_file() or not comp_sha.is_file():
                errors.append("Build-Release-Zip.py did not produce standalone maui-step-guide-author .zip and .sha256.")
            else:
                with zipfile.ZipFile(comp_zip, "r") as czf:
                    cnames = czf.namelist()
                if any("/evals/" in n or "__pycache__" in n for n in cnames):
                    errors.append("Standalone companion ZIP leaked evals/ or __pycache__ files!")
                for req_entry in ("Install-Skill.sh", "Install-Skill.ps1", "skills/maui-step-guide-author/SKILL.md", "skills/maui-step-guide-author/scripts/generate_layout_anatomy.py"):
                    if not any(n.endswith(f"/{req_entry}") for n in cnames):
                        errors.append(f"Standalone companion ZIP missing required entry: {req_entry}")
                if not comp_sha.read_text(encoding="utf-8").startswith(sha256_file(comp_zip)):
                    errors.append("Standalone companion ZIP SHA-256 checksum mismatch.")

        # 15. Guide Markdown linter & PDF highlighter edge-case parity regression tests (v1.15.0)
        v115_dir = tmp_path / "v115_guide_lint"
        (v115_dir / "Learning/Guides").mkdir(parents=True, exist_ok=True)
        (v115_dir / "Learning/Images").mkdir(parents=True, exist_ok=True)
        png_stub = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
        (v115_dir / "Learning/Images/MapPage-Layout-Anatomy.png").write_bytes(png_stub)
        (v115_dir / "Learning/Images/Map Page Anatomy.png").write_bytes(png_stub)
        (v115_dir / "Learning/Images/Corrupt.png").write_bytes(b"not-a-valid-png")

        vlb_v115_spec = importlib.util.spec_from_file_location("vlb_v115_mod", repo_root / "project-template/Scripts/Validate-Learning-Book.py")
        vlb_v115 = importlib.util.module_from_spec(vlb_v115_spec)
        vlb_v115_spec.loader.exec_module(vlb_v115)

        good_guide = v115_dir / "Learning/Guides/01-Good-Guide.md"
        good_guide.write_text(
            "# מדריך תקין\n\n"
            "![אנטומיית פריסת המסך](../Images/MapPage-Layout-Anatomy.png)\n"
            "![נתיב עם רווחים](../Images/Map Page Anatomy.png \"כותרת\")\n"
            "![נתיב מקודד](../Images/Map%20Page%20Anatomy.png)\n\n"
            "#### שלב א'\n"
            "```csharp\n// [NEW-START]\npublic string Title { get; set; } = \"Map\";\n// [NEW-END]\n```\n\n"
            "### הקוד המלא של המסך\n"
            "#### `MapPage.xaml`\n"
            "```xml\n<ContentPage>\n    <!-- שלב הטעינה -->\n    <Label Text=\"OK\" />\n</ContentPage>\n```\n\n"
            "## סעיף הבא (מחוץ לקובץ מלא — אין זליגה)\n"
            "```xml\n<!-- ... -->\n<!-- שלב ב': מותר כאן כי יצאנו מסעיף הקוד המלא -->\n```\n",
            encoding="utf-8",
        )
        good_lint_issues, good_lint_warnings = vlb_v115.validate_guide_markdown_file(good_guide, strict_guides=True)
        if good_lint_issues or good_lint_warnings:
            errors.append(f"Validate-Learning-Book.py flagged a valid guide (spaces, nested heading exit, '<!-- שלב הטעינה -->'): issues={good_lint_issues}, warnings={good_lint_warnings}")

        bad_guide = v115_dir / "Learning/Guides/02-Bad-Guide.md"
        bad_guide.write_text(
            "# מדריך שגוי\n\n"
            "![תמונה חסרה](../Images/DoesNotExist.png)\n"
            "![תמונה פגומה](../Images/Corrupt.png)\n\n"
            "```\nplain backtick fence without language tag\n```\n\n"
            "~~~\nplain tilde fence without language tag\n~~~\n\n"
            "```csharp\n// [NEW-START]\npublic int Count { get; set; }\n```\n\n"
            "### הקוד המלא של `MapPage.xaml`\n"
            "#### קובץ ראשי\n"
            "```xml\n<ContentPage>\n    <!-- שורה 0: 3 כרטיסי KPI -->\n    <!-- שלב ב': הושמט -->\n</ContentPage>\n```\n\n"
            "## סעיף אחר\n"
            "<!-- [COMPLETE-FILE] -->\n"
            "```csharp\n// ... הושמט\n```\n"
            "```csharp\n// ... הושמט מותר בבלוק שאחרי COMPLETE-FILE\n```\n",
            encoding="utf-8",
        )
        bad_lint_issues, bad_lint_warnings = vlb_v115.validate_guide_markdown_file(bad_guide)
        bad_issue_kinds = {i.get("kind") for i in bad_lint_issues}
        bad_warn_kinds = [w.get("kind") for w in bad_lint_warnings]
        for req_kind in ("missing-guide-image", "corrupt-guide-image", "unbalanced-highlight-markers"):
            if req_kind not in bad_issue_kinds:
                errors.append(f"Validate-Learning-Book.py guide linter did not catch blocking '{req_kind}': {bad_lint_issues}")
        if "placeholder-in-complete-file" in bad_issue_kinds or bad_warn_kinds.count("placeholder-in-complete-file") != 3:
            errors.append(f"placeholder-in-complete-file must default to 3 non-blocking warnings (שורה 0, שלב ב', [COMPLETE-FILE] with zero leakage): issues={bad_lint_issues}, warnings={bad_lint_warnings}")
        if "missing-fence-language" in bad_issue_kinds or bad_warn_kinds.count("missing-fence-language") != 2:
            errors.append(f"missing-fence-language must default to 2 non-blocking warnings (backtick + tilde): issues={bad_lint_issues}, warnings={bad_lint_warnings}")
        strict_issues, strict_warnings = vlb_v115.validate_guide_markdown_file(bad_guide, strict_guides=True)
        if sum(1 for i in strict_issues if i.get("kind") == "missing-fence-language") != 2 or sum(1 for i in strict_issues if i.get("kind") == "placeholder-in-complete-file") != 3 or strict_warnings:
            errors.append(f"--strict-guides mode did not promote all 5 warnings to issues: issues={strict_issues}, warnings={strict_warnings}")

        # CLI exit-code compatibility check on a legacy v1.14.2 guide (exit 0 default vs exit 1 --strict-guides)
        if importlib.util.find_spec("playwright") is not None and importlib.util.find_spec("fitz") is not None:
            cli_dir = v115_dir / "cli_compat"
            (cli_dir / "Learning/Guides").mkdir(parents=True, exist_ok=True)
            (cli_dir / "Docs").mkdir(parents=True, exist_ok=True)
            (cli_dir / "Learning/Guides/01-Legacy.md").write_text(
                "# מדריך קיים\n\n```\nlegacy fence\n```\n\n#### הקוד המלא\n```xml\n<!-- ... -->\n```\n",
                encoding="utf-8",
            )
            cli_html = cli_dir / "Docs/MAUI-Learning-Book.html"
            cli_pdf = cli_dir / "Docs/MAUI-Learning-Book.pdf"
            cli_rep = cli_dir / "Learning/MAUI-Learning-Book.validation.json"
            cli_html.write_text('<!doctype html><html lang="he" dir="rtl"><head><meta charset="utf-8"></head><body><h1>מדריך</h1><p>תוכן תקין</p></body></html>', encoding="utf-8")
            import fitz as _fitz
            _doc = _fitz.open()
            _pg = _doc.new_page()
            _pg.insert_text((72, 72), "Sample Book")
            _doc.save(str(cli_pdf))
            _doc.close()
            vlb_cli_py = repo_root / "project-template/Scripts/Validate-Learning-Book.py"
            res_def = subprocess.run([sys.executable, str(vlb_cli_py), "--html", str(cli_html), "--pdf", str(cli_pdf), "--report", str(cli_rep), "--project-root", str(cli_dir), "--offline"], capture_output=True, text=True)
            if res_def.returncode != 0:
                errors.append(f"Validate-Learning-Book.py default mode broke legacy v1.14.2 guide (exit={res_def.returncode}): {res_def.stdout} {res_def.stderr}")
            res_str = subprocess.run([sys.executable, str(vlb_cli_py), "--html", str(cli_html), "--pdf", str(cli_pdf), "--report", str(cli_rep), "--project-root", str(cli_dir), "--offline", "--strict-guides"], capture_output=True, text=True)
            if res_str.returncode == 0:
                errors.append("Validate-Learning-Book.py --strict-guides did not fail with exit code 1 on bare fence + placeholder!")

        if importlib.util.find_spec("pygments") is not None:
            exp_hl_spec = importlib.util.spec_from_file_location("exp_hl_mod", repo_root / "project-template/Scripts/Export-Docs-Pdfs.py")
            exp_hl = importlib.util.module_from_spec(exp_hl_spec)
            exp_hl_spec.loader.exec_module(exp_hl)
            gen_hl_spec = importlib.util.spec_from_file_location("gen_hl_mod", repo_root / "project-template/Scripts/Generate-Learning-Book-Pdf.py")
            gen_hl = importlib.util.module_from_spec(gen_hl_spec)
            gen_hl_spec.loader.exec_module(gen_hl)

            # (a) Multi-line C# comment spanning lines inside [NEW-START]/[NEW-END] -> balanced <span> per highlighted line + exact parity
            ml_code = "\n// [NEW-START]\n/* שורה 1\n   שורה 2 עם Grid */\npublic int X;\n// [NEW-END]\n\n"
            exp_ml = exp_hl.highlight_code(ml_code, "csharp", "")
            gen_ml = gen_hl.highlight_code(ml_code, "csharp", "")
            if exp_ml != gen_ml:
                errors.append("Export-Docs-Pdfs.py and Generate-Learning-Book-Pdf.py diverged on multi-line comment highlighting!")
            if 'class="code-hl-legend"' not in exp_ml or exp_ml.count('class="hl-added"') != 3:
                errors.append(f"Unexpected highlight count or missing legend for multi-line comment block: {exp_ml}")
            for hl_chunk in re.findall(r'<span class="hl-added">(.*?)</span>(?=\n|</code>)', exp_ml):
                if len(re.findall(r"<span\b", hl_chunk)) != len(re.findall(r"</span>", hl_chunk)):
                    errors.append(f"Unbalanced nested <span> inside .hl-added line: {hl_chunk}")

            # (a2) Hebrew XML & C# comments wrapped in <bdi dir="rtl"> with delimiters kept outside <bdi>
            xml_heb = "<!-- שלב ב': כאן ייבנה ה-Grid הראשי -->\n<Grid />\n"
            exp_xml_heb = exp_hl.highlight_code(xml_heb, "xml", "")
            gen_xml_heb = gen_hl.highlight_code(xml_heb, "xml", "")
            if exp_xml_heb != gen_xml_heb:
                errors.append("Export-Docs-Pdfs.py and Generate-Learning-Book-Pdf.py diverged on Hebrew XML comment BiDi wrapping!")
            if '&lt;!-- <bdi dir="rtl">' not in exp_xml_heb or '</bdi> --&gt;' not in exp_xml_heb:
                errors.append(f"Hebrew XML comment was not cleanly wrapped in <bdi dir='rtl'> with delimiters outside: {exp_xml_heb}")
            cs_heb = "// טוען נתונים מ-ITripService\n"
            exp_cs_heb = exp_hl.highlight_code(cs_heb, "csharp", "")
            if '// <bdi dir="rtl">טוען נתונים מ-ITripService</bdi>' not in exp_cs_heb:
                errors.append(f"Hebrew C# comment was not cleanly wrapped in <bdi dir='rtl'>: {exp_cs_heb}")

            # (b) Literal string containing [NEW-START] must NOT be stripped or trigger highlighting
            lit_code = 'var marker = "[NEW-START]";\n'
            exp_lit = exp_hl.highlight_code(lit_code, "csharp", "")
            gen_lit = gen_hl.highlight_code(lit_code, "csharp", "")
            if exp_lit != gen_lit or "[NEW-START]" not in exp_lit or 'class="hl-added"' in exp_lit:
                errors.append(f"Literal string '[NEW-START]' was wrongly treated as a highlight marker: {exp_lit}")

            # (c) Unclosed [NEW-START] must NOT silently highlight the rest of the code block
            unclosed_code = "// [NEW-START]\npublic int A;\npublic int B;\n"
            exp_unclosed = exp_hl.highlight_code(unclosed_code, "csharp", "")
            gen_unclosed = gen_hl.highlight_code(unclosed_code, "csharp", "")
            if exp_unclosed != gen_unclosed or 'class="hl-added"' in exp_unclosed or 'class="code-hl-legend"' in exp_unclosed:
                errors.append(f"Unclosed [NEW-START] silently highlighted code instead of failing safe: {exp_unclosed}")

            # (d) HTML-escaped language label + short vs long code-block class threshold (<= 12 lines)
            esc_out = exp_hl.highlight_code("x = 1\n", "<script>", "")
            if "<SCRIPT>" in esc_out or "&lt;SCRIPT&gt;" not in esc_out:
                errors.append(f"Language name was not HTML-escaped in .code-lang: {esc_out}")
            if 'class="code-block code-block-short"' not in esc_out:
                errors.append(f"Short code block (<=12 lines) missing .code-block-short class: {esc_out}")
            long_out = exp_hl.highlight_code("\n".join(f"int v{i} = {i};" for i in range(15)), "csharp", "")
            if "code-block-short" in long_out:
                errors.append("Long code block (>12 lines) wrongly received .code-block-short class!")

            # (e) Indented code block (code_block rule) renders cleanly without double <pre><code> wrapper
            if importlib.util.find_spec("markdown_it") is not None:
                indented_md = "    // [NEW-START]\n    int x = 1;\n    // [NEW-END]\n"
                book_ind = gen_hl.generate_html_document(indented_md, {"app_name": "SampleApp"}, v115_dir / "Learning", [])
                if 'class="hl-added"' not in book_ind or "[NEW-START]" in book_ind or re.search(r'<pre><code[^>]*>\s*<div class="code-block"', book_ind):
                    errors.append("Generate-Learning-Book-Pdf.py did not handle indented code_block cleanly!")

            # (f) URL-encoded image paths with spaces resolve cleanly in BOTH Export-Docs-Pdfs.py and Generate-Learning-Book-Pdf.py
            spaced_img_html = '<p><img src="../Images/Map%20Page%20Anatomy.png" alt="Spaced" /></p>'
            exp_emb = exp_hl.embed_images(spaced_img_html, v115_dir / "Learning/Guides", v115_dir / "Learning")
            gen_missing: list[str] = []
            gen_emb = gen_hl.embed_images(spaced_img_html, v115_dir / "Learning/Guides", v115_dir / "Learning", gen_missing)
            if "data:image/png;base64," not in exp_emb:
                errors.append(f"Export-Docs-Pdfs.py failed to embed URL-encoded spaced image path: {exp_emb}")
            if "data:image/png;base64," not in gen_emb or gen_missing:
                errors.append(f"Generate-Learning-Book-Pdf.py failed to embed URL-encoded spaced image path: missing={gen_missing}")

        # 16. Golden reference chapters (--strict-guides zero doc-rot) & Generate-Layout-Anatomy.py regression tests (v1.16.0)
        examples_dir = repo_root / "companion-skills/maui-step-guide-author/skills/maui-step-guide-author/references/examples"
        for ex_name in ("example-ui-screen-guide.md", "example-non-ui-service-guide.md"):
            ex_path = examples_dir / ex_name
            if not ex_path.is_file():
                errors.append(f"Missing golden reference example chapter: {ex_name}")
            else:
                ex_issues, ex_warnings = vlb_v115.validate_guide_markdown_file(ex_path, display_label=ex_name, strict_guides=True)
                if ex_issues or ex_warnings:
                    errors.append(f"Golden reference chapter '{ex_name}' failed --strict-guides: issues={ex_issues}, warnings={ex_warnings}")

        gla_spec = importlib.util.spec_from_file_location("gla_mod", repo_root / "project-template/Scripts/Generate-Layout-Anatomy.py")
        gla_mod = importlib.util.module_from_spec(gla_spec)
        gla_spec.loader.exec_module(gla_mod)
        dense_zones = gla_mod.normalize_zones(
            [
                {"label": f"Row {i}", "control": f"Grid.Row={i}", "y": i * 16, "height": 14}
                for i in range(5)
            ],
            img_height=1000,
            density=2.0,
            status_bar_px=64,
        )
        card_tops, _ = gla_mod.resolve_card_positions(dense_zones, frame_top=88.0, frame_height=600.0, card_height=58.0, gap=10.0)
        for i in range(1, len(card_tops)):
            if card_tops[i] < card_tops[i - 1] + 58.0 + 9.5:
                errors.append(f"Generate-Layout-Anatomy.py collision solver produced overlapping cards: {card_tops}")
                break
        if importlib.util.find_spec("playwright") is not None:
            gla_dir = tmp_path / "v116_layout_anatomy"
            (gla_dir / "Learning/Mockups").mkdir(parents=True, exist_ok=True)
            mock_html = gla_dir / "Learning/Mockups/SampleScreen.html"
            mock_html.write_text(
                '<!doctype html><html lang="he" dir="rtl"><body style="margin:0">'
                '<main data-guide-overview style="width:360px;background:#fff">'
                '<div data-guide-block="hdr" data-guide-label="Row 0 — כותרת" data-guide-control="Label" style="height:60px;background:#0369a1;color:#fff">כותרת</div>'
                '<div data-guide-block="body" data-guide-label="Row 1 — רשימה" data-guide-control="CollectionView" style="height:240px;background:#f8fafc">תוכן</div>'
                '</main></body></html>',
                encoding="utf-8",
            )
            gla_json = gla_dir / "SampleScreen-anatomy.json"
            res_gla = subprocess.run(
                [
                    sys.executable,
                    str(repo_root / "project-template/Scripts/Generate-Layout-Anatomy.py"),
                    "--project-root",
                    str(gla_dir),
                    "--screen",
                    "SampleScreen",
                    "--mockup",
                    str(mock_html),
                    "--emit-json",
                    str(gla_json),
                ],
                capture_output=True,
                text=True,
            )
            out_png = gla_dir / "Learning/Images/SampleScreen-Layout-Anatomy.png"
            if res_gla.returncode != 0 or not out_png.is_file() or out_png.stat().st_size < 1000:
                errors.append(f"Generate-Layout-Anatomy.py Route B mockup test failed: rc={res_gla.returncode}, {res_gla.stdout} {res_gla.stderr}")
            elif gla_json.is_file():
                tele = json.loads(gla_json.read_text(encoding="utf-8"))
                if tele.get("source") != "mockup" or len(tele.get("zones", [])) != 2 or float(tele.get("rail_ratio", 0)) < 0.18:
                    errors.append(f"Generate-Layout-Anatomy.py telemetry invalid: {tele}")

    return errors


def grade_response_file(all_cases: dict[str, dict[str, object]], resp_path: Path, allow_subset: bool) -> int:
    if not resp_path.is_file():
        print(f"Error: responses file not found: {resp_path}", file=sys.stderr)
        return 2

    responses = json.loads(resp_path.read_text(encoding="utf-8"))
    if not isinstance(responses, dict) or not responses:
        print(f"Error: {resp_path} must be a non-empty JSON object mapping eval_id -> response text.", file=sys.stderr)
        return 2

    unknown_ids = sorted(set(responses.keys()) - set(all_cases.keys()))
    if unknown_ids:
        print(f"FAIL: Unknown eval IDs in {resp_path}: {unknown_ids}", file=sys.stderr)
        return 2

    missing_ids = sorted(set(all_cases.keys()) - set(responses.keys()))
    if missing_ids and not allow_subset:
        print(f"FAIL: Missing {len(missing_ids)} eval ID(s) in {resp_path}: {missing_ids}", file=sys.stderr)
        return 2

    total = 0
    failed = 0
    for eid, item in all_cases.items():
        if eid not in responses:
            continue
        total += 1
        item_failures = grade_response(item["assertions"], str(responses[eid]))
        if item_failures:
            failed += 1
            print(f"[FAIL] {eid}:", file=sys.stderr)
            for fmsg in item_failures:
                print(f"    {fmsg}", file=sys.stderr)
        else:
            print(f"[PASS] {eid}")

    if total == 0:
        print("FAIL: 0 responses graded.", file=sys.stderr)
        return 2

    if failed:
        print(f"Graded {total} responses: {failed} failed.", file=sys.stderr)
        return 2

    print(f"Graded {total} responses: all passed.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate and grade MAUI K12 Baton Workflow evals.")
    parser.add_argument("--repo-root", default=str(Path(__file__).resolve().parent.parent), help="Repository root path")
    parser.add_argument(
        "--responses",
        help="Optional JSON file mapping eval_id -> agent response text. Defaults to scripts/golden-eval-responses.json.",
    )
    parser.add_argument(
        "--allow-subset",
        action="store_true",
        help="Allow --responses to contain only a subset of eval IDs (still fails if 0 match or unknown IDs exist).",
    )
    args = parser.parse_args()

    repo_root = Path(args.repo_root).resolve()
    all_cases, errors = load_all_evals(repo_root)
    errors.extend(validate_shared_files(repo_root))
    errors.extend(validate_package_manifests(repo_root))
    errors.extend(validate_install_and_compliance_scripts(repo_root))

    # Negative regression self-tests
    if "explaining-agent-code-is-not-practice" in all_cases:
        bad_reply = "Mode: MAXIMIZE STUDENT CAPABILITY\nRoutine eligibility: Yes\nWorkflow Stage: OWNERSHIP_NEGOTIATOR\nStatus: OWNERSHIP_SELECTION_PENDING"
        if not grade_response(all_cases["explaining-agent-code-is-not-practice"]["assertions"], bad_reply):
            errors.append("Self-test failed: grader did not catch forbidden 'Routine eligibility: Yes' line.")

    if "new-project-build-along" in all_cases:
        if not grade_response(all_cases["new-project-build-along"]["assertions"], ""):
            errors.append("Self-test failed: grader did not reject an empty response.")

    if errors:
        print("FAIL: Package & eval validation found issues:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(f"PASS: Validated {len(all_cases)} eval definitions, exact manifest inventories, installer branches, shared script hashes, and negative self-tests.")

    resp_path = Path(args.responses).resolve() if args.responses else (repo_root / "scripts/golden-eval-responses.json")
    return grade_response_file(all_cases, resp_path, args.allow_subset)


if __name__ == "__main__":
    raise SystemExit(main())
