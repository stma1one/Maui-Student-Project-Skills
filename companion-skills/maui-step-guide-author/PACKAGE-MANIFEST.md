# Package Manifest

Package: MAUI Step Guide Author Skill (Source-Grounded Learning Books & Bagrut Portfolio)
Version: 1.16.0
Status: classroom-ready
Parent Package: MAUI K12 Baton Workflow Skill (v1.16.0)

## Purpose

Authoring step-by-step .NET MAUI learning books and Ministry of Education 5-unit Project Portfolios (תיק פרויקט — 883589) for new and existing projects — usable both **standalone** and alongside `maui-k12-baton-workflow`. Guides are source-grounded, use small visual and MVVM blocks, auto-generate UML, Screen Flow & ERD architecture diagrams and `UI Layout Anatomy` PNGs (`Generate-Layout-Anatomy.py`), provision and validate xUnit test projects (`Ensure-Test-Project.py` & `Validate-Tests.py`), capture live Android/MAUI DevFlow screenshots when available or HTML visual models via `Capture-Mockup-Blocks.py`, export standalone guide PDFs (`Export-Docs-Pdfs.py`), and validate the final HTML/PDF book (`Validate-Learning-Book.py`) as a blocking gate before publication.

## Included Files

```text
Install-Skill.ps1
Install-Skill.sh
PACKAGE-MANIFEST.md
README.md
scripts/Install-Skill.ps1
scripts/Install-Skill.sh
skills/maui-step-guide-author/SKILL.md
skills/maui-step-guide-author/evals/evals.json
skills/maui-step-guide-author/references/bagrut-portfolio-structure.md
skills/maui-step-guide-author/references/examples/example-non-ui-service-guide.md
skills/maui-step-guide-author/references/examples/example-ui-screen-guide.md
skills/maui-step-guide-author/references/examples/ref-01-erd-crowsfoot.png
skills/maui-step-guide-author/references/examples/ref-02-states-and-anatomy.png
skills/maui-step-guide-author/references/examples/ref-03-behavior-and-tuning.png
skills/maui-step-guide-author/references/examples/ref-04-mvvm-lifecycle.png
skills/maui-step-guide-author/references/examples/ref-05-binding-converters-anatomy.png
skills/maui-step-guide-author/references/examples/ref-06-sequence-flow.png
skills/maui-step-guide-author/references/examples/ref-07-ai-json-mapping.png
skills/maui-step-guide-author/references/guide-template.md
skills/maui-step-guide-author/references/html-mockup-guide.md
skills/maui-step-guide-author/scripts/capture_mockup_blocks.py
skills/maui-step-guide-author/scripts/ensure_maui_devflow.py
skills/maui-step-guide-author/scripts/ensure_test_project.py
skills/maui-step-guide-author/scripts/export_docs_pdfs.py
skills/maui-step-guide-author/scripts/generate_architecture_diagrams.py
skills/maui-step-guide-author/scripts/generate_book_pdf.py
skills/maui-step-guide-author/scripts/generate_layout_anatomy.py
skills/maui-step-guide-author/scripts/requirements-learning-book.txt
skills/maui-step-guide-author/scripts/validate_bagrut_compliance.py
skills/maui-step-guide-author/scripts/validate_learning_book.py
skills/maui-step-guide-author/scripts/validate_tests.py
```

## Skill Metadata

Name:

```text
maui-step-guide-author
```

Primary trigger:

```text
Create or extend source-grounded .NET MAUI learning books, screen guides, live MAUI DevFlow screenshots when installed and working (with HTML visual mockups as fallback), architecture diagrams (UML + Screen Flow), and validated HTML/PDF Project Portfolios (883589).
```

Compatible Hosts:

- Antigravity / Gemini CLI (.agents/skills)
- Claude Code
- Codex
