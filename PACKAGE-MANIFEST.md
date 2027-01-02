# Package Manifest

Package: MAUI K12 Baton Workflow Skill
Version: 1.16.0
Status: classroom-ready

> **Single Source of Truth:** The canonical package version lives in [`VERSION`](VERSION). For release notes and teacher upgrade instructions, see [`CHANGELOG.md`](CHANGELOG.md). For Semantic Versioning, breaking-change rules, and the unified lockstep policy for `maui-step-guide-author`, see [`VERSIONING.md`](VERSIONING.md).

## Purpose

Reusable agent workflow for .NET MAUI high-school student projects. It prevents coding agents from overwhelming students by splitting feature work into planning, confirmation, concept teaching, ownership negotiation, execution, code learning review, and verification stages, with optional live MAUI DevFlow runtime verification (when installed and supported on the active target platform), Ministry of Education 5-unit (883589) compliance tracking, and source-grounded Hebrew learning books and validated PDF compilation (`Docs/MAUI-Learning-Book.pdf`).

## Complete Package File Inventory (118 Files)

```text
.gitattributes
.github/workflows/ci.yml
.github/workflows/release.yml
.github/workflows/upgrade-test.yml
.gitignore
AGENTS.md
AUTHORS.md
CHANGELOG.md
CITATION.cff
CLAUDE.md
LICENSE
NOTICE
PACKAGE-MANIFEST.md
README.md
VERSION
VERSIONING.md
companion-skills/maui-step-guide-author/Install-Skill.ps1
companion-skills/maui-step-guide-author/Install-Skill.sh
companion-skills/maui-step-guide-author/PACKAGE-MANIFEST.md
companion-skills/maui-step-guide-author/README.md
companion-skills/maui-step-guide-author/scripts/Install-Skill.ps1
companion-skills/maui-step-guide-author/scripts/Install-Skill.sh
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/SKILL.md
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/evals/evals.json
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/references/bagrut-portfolio-structure.md
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/references/examples/example-non-ui-service-guide.md
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/references/examples/example-ui-screen-guide.md
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/references/examples/ref-01-erd-crowsfoot.png
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/references/examples/ref-02-states-and-anatomy.png
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/references/examples/ref-03-behavior-and-tuning.png
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/references/examples/ref-04-mvvm-lifecycle.png
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/references/examples/ref-05-binding-converters-anatomy.png
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/references/examples/ref-06-sequence-flow.png
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/references/examples/ref-07-ai-json-mapping.png
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/references/guide-template.md
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/references/html-mockup-guide.md
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/scripts/capture_mockup_blocks.py
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/scripts/ensure_maui_devflow.py
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/scripts/ensure_test_project.py
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/scripts/export_docs_pdfs.py
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/scripts/generate_architecture_diagrams.py
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/scripts/generate_book_pdf.py
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/scripts/generate_layout_anatomy.py
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/scripts/requirements-learning-book.txt
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/scripts/validate_bagrut_compliance.py
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/scripts/validate_learning_book.py
companion-skills/maui-step-guide-author/skills/maui-step-guide-author/scripts/validate_tests.py
project-template/.agents/MAUI-Agent-Mode.json
project-template/.agents/templates/phase-status-template.md
project-template/AGENTS.md
project-template/Learning/AI-And-External-Code-Attribution.md
project-template/Learning/Bagrut-Compliance.md
project-template/Learning/Current-Phase.md
project-template/Learning/MAUI-Learning-Book.md
project-template/Learning/Student-Mastery.md
project-template/Learning/Test-Documentation.md
project-template/Scripts/Audit-DI.ps1
project-template/Scripts/Audit-DI.sh
project-template/Scripts/Capture-Mockup-Blocks.py
project-template/Scripts/Check-Learning-Book-Prerequisites.py
project-template/Scripts/Ensure-Maui-DevFlow.ps1
project-template/Scripts/Ensure-Maui-DevFlow.py
project-template/Scripts/Ensure-Maui-DevFlow.sh
project-template/Scripts/Ensure-Test-Project.ps1
project-template/Scripts/Ensure-Test-Project.py
project-template/Scripts/Ensure-Test-Project.sh
project-template/Scripts/Export-Docs-Pdfs.ps1
project-template/Scripts/Export-Docs-Pdfs.py
project-template/Scripts/Export-Docs-Pdfs.sh
project-template/Scripts/Generate-Architecture-Diagrams.ps1
project-template/Scripts/Generate-Architecture-Diagrams.py
project-template/Scripts/Generate-Architecture-Diagrams.sh
project-template/Scripts/Generate-Layout-Anatomy.ps1
project-template/Scripts/Generate-Layout-Anatomy.py
project-template/Scripts/Generate-Layout-Anatomy.sh
project-template/Scripts/Generate-Learning-Book-Pdf.ps1
project-template/Scripts/Generate-Learning-Book-Pdf.py
project-template/Scripts/Generate-Learning-Book-Pdf.sh
project-template/Scripts/Learning-Book-Requirements.txt
project-template/Scripts/Record-Learning-Change.ps1
project-template/Scripts/Record-Learning-Change.sh
project-template/Scripts/Setup-Learning-Book.ps1
project-template/Scripts/Setup-Learning-Book.sh
project-template/Scripts/Setup-Skills.ps1
project-template/Scripts/Setup-Skills.sh
project-template/Scripts/Validate-Bagrut-Compliance.ps1
project-template/Scripts/Validate-Bagrut-Compliance.py
project-template/Scripts/Validate-Bagrut-Compliance.sh
project-template/Scripts/Validate-Learning-Book.ps1
project-template/Scripts/Validate-Learning-Book.py
project-template/Scripts/Validate-Learning-Book.sh
project-template/Scripts/Validate-Maui-ObsoleteApis.ps1
project-template/Scripts/Validate-Maui-ObsoleteApis.sh
project-template/Scripts/Validate-Maui-Version.ps1
project-template/Scripts/Validate-Maui-Version.sh
project-template/Scripts/Validate-Maui-XamlResources.ps1
project-template/Scripts/Validate-Maui-XamlResources.sh
project-template/Scripts/Validate-Packages.ps1
project-template/Scripts/Validate-Packages.py
project-template/Scripts/Validate-Packages.sh
project-template/Scripts/Validate-Tests.ps1
project-template/Scripts/Validate-Tests.py
project-template/Scripts/Validate-Tests.sh
scripts/Build-Release-Zip.py
scripts/Check-Version.py
scripts/Install-Skill.ps1
scripts/Install-Skill.sh
scripts/Run-Evals.py
scripts/Set-Maui-Agent-Mode.ps1
scripts/Set-Maui-Agent-Mode.sh
scripts/golden-eval-responses.json
skills/maui-k12-baton-workflow/SKILL.md
skills/maui-k12-baton-workflow/evals/evals.json
skills/maui-k12-baton-workflow/references/bagrut-5u-requirements.md
skills/maui-k12-baton-workflow/references/maui-specialist-guardrails.md
skills/maui-k12-baton-workflow/references/student-capability-gates.md
tests/adversarial-scenarios.json
tests/upgrade/test_upgrade.py
```

## Skill Metadata

Name:

```text
maui-k12-baton-workflow
```

Companion Skill (Unified Lockstep Version):

```text
maui-step-guide-author (v1.16.0)
```

## Required Target Project Files (Installed by `Install-Skill`)

```text
AGENTS.md
.agents/skills/.installed-version
.agents/skills/maui-k12-baton-workflow/SKILL.md
.agents/skills/maui-k12-baton-workflow/references/bagrut-5u-requirements.md
.agents/skills/maui-k12-baton-workflow/references/maui-specialist-guardrails.md
.agents/skills/maui-k12-baton-workflow/references/student-capability-gates.md
.agents/skills/maui-step-guide-author/SKILL.md
.agents/skills/maui-step-guide-author/references/bagrut-portfolio-structure.md
.agents/skills/maui-step-guide-author/references/examples/*
.agents/skills/maui-step-guide-author/references/guide-template.md
.agents/skills/maui-step-guide-author/references/html-mockup-guide.md
.agents/skills/maui-step-guide-author/scripts/*
.agents/MAUI-Agent-Mode.json
.agents/templates/phase-status-template.md
Learning/Current-Phase.md
Learning/MAUI-Learning-Book.md
Learning/Student-Mastery.md
Learning/Bagrut-Compliance.md
Learning/AI-And-External-Code-Attribution.md
Learning/Test-Documentation.md
Learning/Guides/
Learning/Mockups/
Learning/Images/
Learning/Diagrams/
Scripts/*
```
*(Note: `evals/` directories and `Set-Maui-Agent-Mode.*` instructor scripts are intentionally excluded from student project installations and release ZIP archives).*

## Release History & Versioning Policy

- Release notes and per-release teacher upgrade instructions: [`CHANGELOG.md`](CHANGELOG.md)
- Semantic Versioning, breaking-change rules, and lockstep policy: [`VERSIONING.md`](VERSIONING.md)

## License

Licensed under the Apache License, Version 2.0. Copyright 2026 Tal Simon. See `LICENSE` and `NOTICE` for details.
