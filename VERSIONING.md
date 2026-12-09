# Versioning & Release Policy

This package follows [Semantic Versioning 2.0.0](https://semver.org/) (`MAJOR.MINOR.PATCH`).

## Single Source of Truth

The canonical package version lives in one file at the repository root:

- [`VERSION`](VERSION)

Every other version reference across the repository (`README.md`, `PACKAGE-MANIFEST.md`, `companion-skills/maui-step-guide-author/PACKAGE-MANIFEST.md`, `CITATION.cff`, `AGENTS.md`, `CLAUDE.md`, `project-template/AGENTS.md`, and the top entry of `CHANGELOG.md`) must match `VERSION`.

Enforcement:

```bash
python3 scripts/Check-Version.py
```

CI (`.github/workflows/ci.yml`) and the release workflow (`.github/workflows/release.yml`) fail immediately if any reference drifts out of sync with `VERSION` or if a git release tag (`vX.Y.Z`) does not equal `v` + `VERSION`.

## Companion Skill Versioning Policy (Unified Lockstep)

This repository distributes two tightly coupled skills:

1. Main skill: `maui-k12-baton-workflow`
2. Companion skill: `maui-step-guide-author`

**Decision:** Both skills share **one unified lockstep version** defined by the root `VERSION` file.

**Rationale:**
- `maui-step-guide-author` scripts are mirrored directly into `project-template/Scripts/` and invoked by `maui-k12-baton-workflow` Stage 7 (`VERIFICATION_AUDITOR`).
- Lockstep versioning eliminates version-compatibility matrices for teachers and students: a student project at `.agents/skills/.installed-version` = `1.6.0` is guaranteed to have matching workflow rules, guide templates, and PDF/validation scripts.

## What Constitutes a Breaking Change (MAJOR Bump)

Increment **`MAJOR`** (`X.0.0`) and include explicit migration steps in `CHANGELOG.md` under `### Teacher Upgrade Action` whenever a release introduces any of the following:

1. **`Learning/*.md` Structural Changes:** Renaming, removing, or changing required headings/table columns in `Learning/Current-Phase.md`, `Learning/Student-Mastery.md`, `Learning/Bagrut-Compliance.md`, `Learning/AI-And-External-Code-Attribution.md`, or `Learning/Test-Documentation.md` such that existing student files fail validation or cannot be parsed by updated scripts.
2. **`.agents/MAUI-Agent-Mode.json` Schema Changes:** Adding required fields without safe backwards-compatible defaults, renaming/removing keys, or changing the runtime semantics of existing flags (`studentCapabilityMode`, `includeTests`, `testManagementMode`).
3. **Baton Workflow Protocol Changes:** Renaming, removing, or reordering the 7 Baton stages (`PLANNING_COACH`, `PLAN_CONFIRMATION`, `CONCEPT_TUTOR`, `OWNERSHIP_NEGOTIATOR`, `EXECUTION_AGENT`, `CODE_LEARNING_REVIEWER`, `VERIFICATION_AUDITOR`) or changing required status block fields (`Role:`, `Status:`, `Next Stage:`).
4. **Breaking Script / Output Contracts:** Removing or renaming documented CLI flags on `Install-Skill`, `Setup-Skills`, or `Scripts/*`, or changing default artifact paths in a way that breaks existing student projects without an automatic fallback.

> **Upgrade Safety:** When `Install-Skill.ps1` / `Install-Skill.sh` runs with `-Upgrade` / `--upgrade` and detects a `MAJOR` version jump against `.agents/skills/.installed-version`, it prints a prominent `[MAJOR UPGRADE WARNING]` directing the teacher/student to review `CHANGELOG.md` migration instructions.

## MINOR vs. PATCH Changes

- **`MINOR` (`1.X.0`):** Backwards-compatible features, new official references, new validation checks or evals, additive CLI flags, new optional templates, or release/tooling enhancements. Existing student projects upgrade safely with `-Upgrade` / `--upgrade`.
- **`PATCH` (`1.6.X`):** Backwards-compatible bug fixes, PowerShell/Bash portability fixes, typo corrections, or documentation clarifications.

## Installed Version Tracking in Student Projects

Every installation or upgrade writes the installed version to:

- `.agents/skills/.installed-version` (Project scope)
- `~/.codex/skills/.installed-version` (Codex user scope)
- `~/.claude/skills/.installed-version` (ClaudeCode user scope)

This enables:
- Clear upgrade logs: `Upgrading MAUI K12 Baton Workflow: v1.5.9 -> v1.6.0`
- Automatic `[MAJOR UPGRADE WARNING]` detection on major jumps
- Quick classroom auditing so a teacher can see which version is installed in each student repository.

## Release Checklist

1. Bump the root `VERSION` file (`X.Y.Z`).
2. Add a new `## [X.Y.Z] - YYYY-MM-DD` section at the top of `CHANGELOG.md` (including `### Teacher Upgrade Action`).
3. Sync version strings in `README.md`, `PACKAGE-MANIFEST.md`, `companion-skills/maui-step-guide-author/PACKAGE-MANIFEST.md`, `CITATION.cff`, `AGENTS.md`, `CLAUDE.md`, and `project-template/AGENTS.md`.
4. Verify locally:
   ```bash
   python3 scripts/Check-Version.py --tag vX.Y.Z
   python3 scripts/Run-Evals.py
   ```
5. Commit, create an annotated/lightweight tag `vX.Y.Z`, and push:
   ```bash
   git tag vX.Y.Z
   git push origin main --tags
   ```
6. GitHub Actions (`.github/workflows/release.yml`) automatically verifies the tag against `VERSION`, runs all evals and upgrade tests, builds `dist/maui-k12-baton-workflow-vX.Y.Z.zip` (excluding `evals/` and `Set-Maui-Agent-Mode.*`) + `.sha256`, and publishes the GitHub Release with the extracted `CHANGELOG.md` notes.
7. **Post-Push CI Verification (Mandatory):** After pushing, verify all triggered GitHub Actions workflows (`CI`, `Upgrade Safety Test` on both `ubuntu-latest` and `windows-latest`, and `Release`) finish with `success` before reporting completion:
   ```bash
   gh run list --limit 5
   gh run watch <run-id> --compact --exit-status
   ```
