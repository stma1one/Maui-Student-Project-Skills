---
name: maui-step-guide-author
description: Create or extend source-grounded .NET MAUI learning books, screen guides, HTML visual mockups, and validated HTML/PDF learning artifacts. Trigger during PLANNING_COACH when planning a learning book/roadmap, or during CODE_LEARNING_REVIEWER when authoring chapter guides (`Learning/Guides/<ScreenName>-Guide.md`) and compiling the Hebrew PDF learning book.
---
# MAUI Step Guide Author

## Purpose

Turn a real .NET MAUI project into a learning journey the student can follow, change, and explain. The durable source is Markdown; HTML mockups and the compiled HTML/PDF book are derived artifacts.

Teach the project that exists. Do not invent packages, services, data models, namespace names, or visual behavior merely to make a guide look complete.

Always write learning-book explanations and guides in **Hebrew** while preserving **English** code identifiers (C#, XAML, .NET types, properties, methods, and file paths).

## Relationship to the Baton Workflow

This skill complements `maui-k12-baton-workflow`; it never bypasses its planning, concept, ownership, or test-coverage gates.

- For a new learning book or an existing-project roadmap, use this skill during planning to map the journey before code is written.
- For an implemented screen or feature, use it during `CODE_LEARNING_REVIEWER` to create the factual chapter and artifacts.
- If the baton workflow is active, end at its current waiting stage. Do not turn a guide request into permission to dump a whole implementation.

## Choose the Guide Mode

Begin by identifying one mode with the user:

1. **New-project build-along**: create a sequence from an empty solution to the agreed outcome.
2. **Existing-project learning book**: inspect the current code, agree on the end goal, and choose the smallest useful milestones from the current state to that goal.
3. **UI replication**: deconstruct an existing or supplied design into visual and MVVM blocks while clearly labelling the HTML mockup as a visual model, not an emulator capture.

For an existing project, first record facts: solution/projects, relevant screens, ViewModels, models, services, navigation, resources, dependencies, tests, and current learning artifacts. Then propose a short roadmap that states each milestone's outcome, prerequisites, files, crucial concept, and verification. Ask the user to choose or correct the order before authoring chapters.

## Chapter Contract

Read `references/guide-template.md` whenever authoring a screen chapter, and read `references/bagrut-portfolio-structure.md` when structuring or reviewing the full 8-chapter Ministry of Education Project Portfolio (תיק פרויקט — 883589). Follow the **4-stage high-school chapter standard**:
1. **Visual Diagram First:** Show an annotated diagram of states, forces/coordinates, MVVM loop, binding anatomy, sequence flow, or JSON mapping *before* code.
2. **Micro-Part Snippets + "שיקול עיצובי" Callouts:** Break each class into focused micro-parts with inline Hebrew comments explaining *why*, paired with design-decision callouts.
3. **Parameter Tuning Lab ("מעבדת ניסויים"):** Include a concise table (`פרמטר וערך נוכחי` | `הגדלת הערך` | `הקטנת הערך`) wherever tunable constants exist.
4. **Complete Assembled File + Explicit Wiring:** Provide the full assembled class/file (no `/* ... */` omissions for core files), explicit DI/Shell/Manifest/NuGet wiring, evidence, and student checkpoint.

Always list **actual C# types** (`int`, `double`, `string`, `bool`, `ICommand`, `Task`, etc.) in every class member table — never generic `"Property"` / `"Field"` / `"Method"` labels.

Keep each chapter source-grounded and give every code or UI block this compact contract:

1. **Goal and visible result**: what changes for the user or learner.
2. **Where it belongs**: exact file/layer and why that layer owns it.
3. **Small block**: only the new or changed code; mark unchanged context rather than pasting whole files.
4. **Why it works**: explain data flow, layout choice, state, command, or service boundary in student language (Hebrew with English identifiers).
5. **Evidence**: a snapshot, build/test command, expected behavior, or a narrow manual check.
6. **Student checkpoint**: one applied prediction, explanation, or small follow-up task appropriate to the current baton stage.

Use analytical tables only when they reduce cognitive load. For example, map a `CollectionView` to its collection and item template, or map a command to its `CanExecute` condition. Do not force a fixed number of blocks or tables onto every chapter.

## Block Strategy

Build from the outside in and keep visual and logic blocks paired where useful:

- Visual blocks: page shell, layout backbone, content sections, data templates, input/actions, loading/error feedback.
- Logic blocks: state properties, injected dependencies, commands, `CanExecute` refresh, async/error flow, and service calls.

Explain why a `Grid`, stack layout, `CollectionView`, `Border`, resource, binding mode, or command is appropriate for this screen. Respect the MAUI workflow guardrails: compiled bindings when known, `CanExecute` for meaningful command conditions, `IsLoading` with `ActivityIndicator`, and explicit student-readable property setters when required.

## Visual Mockups and Snapshots

Read `references/html-mockup-guide.md` when a chapter needs visual snapshots. HTML is used because an emulator may be unavailable; it is a teaching diagram, not proof that the native MAUI page rendered.

Mark the mockup with these stable attributes:

```html
<main data-guide-overview>
  <section data-guide-block="hero">...</section>
  <section data-guide-block="summary">...</section>
</main>
```

Use the bundled generic tool, after copying it into the target project's `Scripts` folder:

```powershell
python .\Scripts\Capture-Mockup-Blocks.py `
  --mockup .\Learning\Mockups\Dashboard.html `
  --screen Dashboard
```

It writes one overview image, one image per marked block, and a snapshot manifest under `Learning/Images`. Embed only generated image paths in the completed guide. Missing selectors or zero blocks are failures, not optional warnings.

## Book Compilation and Validation

Read the relevant bundled scripts only when generating artifacts:

- `scripts/generate_book_pdf.py` compiles the Markdown book and guides.
- `scripts/export_docs_pdfs.py` (`Scripts/Export-Docs-Pdfs.ps1/.sh/.py`) exports individual `Learning/Guides/*.md` chapters into `<MauiProjectDir>/Docs/Guides/*.{pdf,html}` and standalone `Learning/Diagrams/*.html` diagrams into `<MauiProjectDir>/Docs/Diagrams/*.{pdf,html}` (alongside `Views/` and `ViewModels/`) with clickable relative `LINK_URI` links. `Learning/` at the solution root remains unchanged.
- `scripts/validate_learning_book.py` validates the generated HTML and PDF.
- `scripts/generate_architecture_diagrams.py` scans the project's C#/XAML files to generate `Learning/Diagrams/Screen-Flow.mmd`, `Learning/Diagrams/Architecture-UML.mmd`, `Learning/Diagrams/Architecture-ERD.mmd` (when SQLite/entity models exist), `Learning/Diagrams/Architecture-Diagram-Prompts.md`, `Learning/Diagrams/Architecture-Preview.html`, and publication-ready visual PNGs (`Learning/Images/Architecture-Overview.png`, `Screen-Flow.png`, `Architecture-UML.png`, and `Architecture-ERD.png` with automatic SVG Crow's-Foot `||` / `o<` FK relationship connectors).
- For core features requiring a step-by-step **Data Flow / Sequence Diagram** (`UI & Data` -> `Service / C#` -> `DB / External API`), use the 3-Lane Color-Coded Data Flow HTML template in `references/html-mockup-guide.md` (`Learning/Mockups/<Feature>-DataFlow.html` + `Capture-Mockup-Blocks.py --viewport-width 1120`).
- **Lazy-Loaded Visual Reference Gallery (`references/examples/ref-01..07.png`):** When creating a diagram PNG, read *only* the single matching reference image from `references/examples/` (see the mapping table in `references/html-mockup-guide.md`) and follow the SVG RTL isolation rules (`direction="ltr"` on English/code `<text>` elements) plus mandatory Vision self-check (`read_file`) before embedding.
- `scripts/validate_bagrut_compliance.py` validates `Learning/Bagrut-Compliance.md` and `Learning/AI-And-External-Code-Attribution.md`.
- `scripts/requirements-learning-book.txt` lists Python dependencies.

Install dependencies deliberately; do not install packages silently:

```powershell
python -m pip install -r .\Scripts\Learning-Book-Requirements.txt
python -m playwright install chromium
```

Generate the book with validation enabled (the default):

```powershell
python .\Scripts\Generate-Learning-Book-Pdf.py
```

The generated validation report must pass before calling the book publication-ready. It checks unresolved or placeholder images, HTML overflow in tables and code blocks at exact A4 printable width (`688px`), clipped or overflowing table columns (`table-column-clipped`), broken/wrapped method names or column names inside table cells (`table-identifier-wrapped`), UML Class / ERD diagrams that exceed single A4 page height or lack `break-inside: avoid` (`diagram-page-split-risk`; code listings are explicitly allowed to span multiple pages), unlinked bare URLs (`unlinked-bare-url`), malformed or unreachable links (`invalid-link`, `broken-link`), PDF clickable URI link annotations (`pdf-missing-link-annotations`), empty PDF pages, text that extends beyond a page boundary, and unresolved guide placeholders. A failed report means the output needs correction and regeneration. It is an automated safety net; visually inspect a high-risk layout or a changed print stylesheet as well.

## Required Artifacts

```text
Learning/MAUI-Learning-Book.md                 canonical book and roadmap
Learning/Bagrut-Compliance.md                  5-unit rubric contents & status tracker
Learning/AI-And-External-Code-Attribution.md   separate AI/external code log & APA bibliography
Learning/Diagrams/Screen-Flow.mmd              generated Mermaid screen flow diagram
Learning/Diagrams/Architecture-UML.mmd         generated Mermaid UML class diagram
Learning/Diagrams/Architecture-ERD.mmd         generated Mermaid ERD (when DB/SQLite models exist)
Learning/Diagrams/Architecture-Diagram-Prompts.md saved diagram prompts & Mermaid sources
Learning/Images/Architecture-Overview.png      generated 4-layer architecture overview + DI/Tests sidebar
Learning/Images/Screen-Flow.png                generated SVG screen flow tree diagram
Learning/Images/Architecture-UML.png           generated 4-swimlane UML class diagram
Learning/Images/Architecture-ERD.png           generated visual ERD (when DB/SQLite models exist)
Learning/Guides/<ScreenName>-Guide.md          screen or feature chapter
Learning/Mockups/<ScreenName>.html             optional visual teaching model
Learning/Images/<ScreenName>-overview.png      generated overview
Learning/Images/<ScreenName>-block<N>-*.png    generated block snapshots
Learning/MAUI-Learning-Book.html                derived HTML book
<MauiProjectDir>/Docs/MAUI-Learning-Book.pdf  derived PDF book (with .html)
<MauiProjectDir>/Docs/Guides/*.{pdf,html}     standalone finished guides
<MauiProjectDir>/Docs/Diagrams/*.{pdf,html}   standalone finished diagrams
Learning/MAUI-Learning-Book.validation.json    generated validation report
```

Update the book index after adding a guide. Keep the book append-only when the parent workflow requires it.

## Quality Bar

Before presenting a guide or book as complete, verify that:

- every chapter/guide opens with the unified **"המטרה והזרימה"** section (what the user gets -> numbered step-by-step flow -> what we build in code);
- **Explain Before Code (הסבר לפני קוד):** new concepts, types, interfaces, and attributes are always explained *before* presenting the code block that uses them (never drop unfamiliar C#/XAML types before explaining why they exist);
- **Zero Internal Infrastructure Jargon, Raw `@startuml`, or Raw Mermaid in PDF:** student-facing guides and `MAUI-Learning-Book.md` must never leak internal agent/workflow infrastructure terms (`MAUI-Agent-Mode.json`, `maui-k12-baton-workflow`, `maui-step-guide-author`, `Workflow Stage:`, `Baton Stage`) or raw `@startuml` blocks. Keep editable ` ```mermaid ` source blocks inside `Learning/*.md` for future maintenance, while ensuring `Generate-Learning-Book-Pdf.py` renders every Mermaid block into a visual PNG image in the compiled PDF (`<MauiProjectDir>/Docs/MAUI-Learning-Book.pdf`, enforced by `raw-mermaid-in-pdf` in `Validate-Learning-Book.py`).
- the roadmap reflects the project's current state and the user's agreed end goal;
- each code block maps to an actual source file and has a reason for its placement;
- snapshots are present for visual blocks and clearly labelled as HTML models;
- **the agent visually inspects the generated PNG files (at minimum `<ScreenName>-overview.png` and any wide blocks / workflow diagrams)** before embedding them in guides and compiling the PDF — do **not** rely solely on `MAUI-Learning-Book.validation.json` to catch visual overlap, RTL alignment issues, or subtle cropping;
- Markdown references resolve and no template placeholder remains in a completed artifact;
- the book validation report passes; and
- the parent workflow's build, test, and learning-documentation checks have evidence.

## Evaluation Coverage

The bundled `evals/evals.json` covers a new-project build-along, an existing-project roadmap, and a UI-replication request. When revising this skill, preserve those distinct paths and add a realistic case before changing the trigger description.

## Live Screenshots via MAUI DevFlow (Route A) vs. Mandatory HTML Mockups & PDF Pipeline (Route B)

1. **Route A — Live Visual Pipeline (`MAUI DevFlow` — When Installed & Working)**:
   - When `Microsoft.Maui.DevFlow.Agent` (project NuGet) and `Microsoft.Maui.Cli` (`dotnet tool install -g Microsoft.Maui.Cli --prerelease`, provisioned by `Scripts/Ensure-Maui-DevFlow.py` / `scripts/ensure_maui_devflow.py` unless opted out via `-SkipDevFlow` / `--skip-devflow` or `-SkipCli` / `--skip-cli`) are installed and actively working on the running target platform/emulator, capture **real runtime screenshots** directly into `Learning/Images/<ScreenName>-live.png` (and step crops into `Learning/Images/<ScreenName>/`) using `maui devflow MAUI screenshot`.
   - Embed these authentic screenshots in `Learning/Guides/<ScreenName>-Guide.md` (and `Learning/MAUI-Learning-Book.md`) for the **883589 Bagrut Project Portfolio** (Chapter 3 Screen Design, Chapter 5 User Manual, and Verification Evidence), then compile the PDF via `python .\Scripts\Generate-Learning-Book-Pdf.py` and verify via `.\Scripts\Validate-Learning-Book.ps1`.
2. **Route B — Mandatory Fallback Visual & PDF Pipeline (`HTML Mockups` + `Capture-Mockup-Blocks.py` + `Generate-Learning-Book-Pdf.py`)**:
   - Whenever `MAUI DevFlow` is not installed, skipped, or not operational on the active target platform, completing the fallback pipeline is a **mandatory blocking requirement** before declaring `Status: COMPLETE`:
     1. Create `Learning/Mockups/<ScreenName>.html` with `data-guide-overview` and `data-guide-block` attributes.
     2. Run `python .\Scripts\Capture-Mockup-Blocks.py` to generate images in `Learning/Images/`.
     3. Embed the generated images into `Learning/Guides/<ScreenName>-Guide.md`.
     4. Run `python .\Scripts\Generate-Learning-Book-Pdf.py` and `.\Scripts\Validate-Learning-Book.ps1` (or `./Scripts/Validate-Learning-Book.sh`), ensuring `<MauiProjectDir>/Docs/MAUI-Learning-Book.pdf` (and `.html`) physically exists and is up to date and `Learning/MAUI-Learning-Book.validation.json` reports `"passed": true`.
