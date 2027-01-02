# Changelog

All notable changes to the **MAUI K12 Baton Workflow Skill** package (including the lockstep companion skill `maui-step-guide-author`) are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](VERSIONING.md).

---

## [1.16.0] - 2027-01-02

### Added
- **Automated `UI Layout Anatomy` Diagram Generator (`Generate-Layout-Anatomy.py` / `.ps1` / `.sh` & companion `generate_layout_anatomy.py`):**
  - Supports **Route A** (live `MAUI DevFlow` / Android screenshots + `--zones <json>` with `--density` DIP-to-pixel scaling and `--status-bar-px` top-inset normalization) and **Route B** (HTML mockups via Playwright DOM `getBoundingClientRect()` auto-measurement on `[data-guide-overview]` / `[data-guide-block]`).
  - Renders 2x retina `Learning/Images/<ScreenName>-Layout-Anatomy.png` diagrams with explicit source badges (`צילום ריצה חי — MAUI DevFlow` vs `מודל לימודי — HTML (אינו צילום אמולטור)`), a proportional external RTL label rail (`> 18%` of frame width), an automatic vertical collision solver, and orthogonal SVG connector lines (zero new Python dependencies beyond Playwright).
- **Standalone Companion Release ZIP (`Build-Release-Zip.py` & `.github/workflows/release.yml`):**
  - Publishes a standalone `maui-step-guide-author-v1.16.0.zip` (+ `.sha256`) alongside `maui-k12-baton-workflow-v1.16.0.zip` (+ `.sha256`) in unified lockstep so teachers and developers can install `maui-step-guide-author` independently on any `.NET MAUI` project.
- **Lazy-Loaded Golden Reference Chapters (`references/examples/example-ui-screen-guide.md` & `example-non-ui-service-guide.md`):**
  - Added a complete UI screen chapter and a complete non-UI Service/API chapter (demonstrating a 1-sentence justified layer-order exception, Mermaid sequence diagram, and `xUnit` verification), continuously linted under `Validate-Learning-Book.py --strict-guides` in `Run-Evals.py` (Section 16) to guarantee zero doc-rot.
- **Expanded Evals & Standalone CI Smoke Coverage (`evals.json`, `golden-eval-responses.json`, `scripts/Run-Evals.py`, `tests/upgrade/test_upgrade.py`):**
  - Added 3 evals (53/53 total: `standalone-guide-author-no-baton`, `baton-precedence-blocks-standalone-bypass`, `non-ui-chapter-justified-layer-exception`), Section 14 standalone ZIP verification, Section 16 strict example + `Generate-Layout-Anatomy.py` tests, and 3 cross-platform (`ubuntu-latest` + `windows-latest`) standalone companion install/upgrade smoke checks in `test_upgrade.py` (16/16 total).

### Changed
- **Standalone-First Architecture & Unidirectional Single Source of Truth (`maui-step-guide-author/SKILL.md`, `maui-specialist-guardrails.md`, `companion-skills/maui-step-guide-author/README.md`):**
  - Refactored `maui-step-guide-author` to be **100% self-contained** with explicit **Standalone Mode** vs **Baton-Integrated Mode** (fail-safe precedence: Baton mode automatically stays active whenever `maui-k12-baton-workflow` or `.agents/MAUI-Agent-Mode.json` is present) and automatic script path resolution (`Scripts/` in project or bundled `scripts/` inside the skill).
  - Consolidated full operational chapter rules inside `maui-step-guide-author/references/` while keeping a crisp ironclad summary in `SKILL.md` and streamlining `maui-specialist-guardrails.md` to a unidirectional delegation pointer.

### Fixed
- **Standalone Companion Installer Completeness & Non-Destructive Upgrade (`companion-skills/maui-step-guide-author/Install-Skill.{ps1,sh}` & `scripts/Install-Skill.{ps1,sh}`):**
  - Added the previously omitted `Export-Docs-Pdfs.py` (`export_docs_pdfs.py`) and new `Generate-Layout-Anatomy.py` (`generate_layout_anatomy.py`) to the standalone companion installer, and added `-Upgrade` / `--upgrade` non-destructive script refresh support preserving student `Learning/*.md` files.

### Teacher Upgrade Action
- **Full Baton Projects:** Run `Install-Skill.ps1 -Target Project -ProjectPath <path> -Upgrade` (or `Install-Skill.sh Project <path> --upgrade`) to refresh `maui-step-guide-author` and install `Generate-Layout-Anatomy.{py,ps1,sh}`.
- **Standalone Guide-Author Projects:** Download `maui-step-guide-author-v1.16.0.zip` and run `Install-Skill.ps1 -Target Project -ProjectPath <path> -Upgrade` (or `./Install-Skill.sh Project <path> --upgrade`). Zero breaking changes.

---

## [1.15.0] - 2027-01-02

### Added
- **5-Stage High-School Chapter Standard (`maui-step-guide-author/SKILL.md`, `references/guide-template.md`, `references/html-mockup-guide.md`, `maui-specialist-guardrails.md`):**
  - Formalized **Producer-Before-Consumer** layer order (`Models/DTOs -> Services/Engines -> ViewModel -> UI Helpers -> View -> App Wiring`) with a one-sentence justified-exception rule when real dependencies reverse order.
  - Added complexity-tiered pre-code Hebrew prose analysis (core classes vs. trivial `< ~25`-line DTOs/converters), dedicated atomic class member tables (one row per public member, keeping injected dependencies/constants/meaningful internal state while omitting mechanical backing fields, plus explicit `BaseViewModel` inherited-member notes), and clean 4-space multi-line C# formatting rules.
  - Standardized **UI Layout Anatomy (`אנטומיית פריסת המסך`)** diagrams as source-agnostic (live `MAUI DevFlow` screenshot preferred, HTML mockup fallback clearly labelled), with cautious `MAUI DevFlow` coordinate guidance (accounting for status-bar inset and display density), Playwright DOM fallback, privacy/empty-state hygiene, and a proportional external label rail (`>= 18%` of frame width).
  - Defined progressive staged XAML and Code-Behind construction using standalone `[NEW-START]` / `[NEW-END]` comment markers under a pragmatic 3-tier default length budget (`< 40` / `40–80` / `> 80` lines, overridable with a 1-line rationale), with the complete assembled file explicitly positioned as a **post-practice verification reference** in `studentCapabilityMode=true` (optionally tagged with `<!-- [COMPLETE-FILE] -->`).
- **Deterministic Guide Markdown Linter (`Validate-Learning-Book.py` & companion `validate_learning_book.py`):**
  - Added `validate_guide_markdown_file()` / `validate_guide_markdown_files()` validating balanced `[NEW-START]`/`[NEW-END]` markers, referenced guide image existence (`missing-guide-image`), image header/magic-byte integrity (`corrupt-guide-image`, supporting paths with spaces, URL-encoding, and optional titles), bare code fences (`missing-fence-language`), and omission placeholders inside complete-file sections (`placeholder-in-complete-file`) with nested heading-level tracking and single-block `<!-- [COMPLETE-FILE] -->` scoping (zero leakage across headings and zero false positives on legitimate comments such as `<!-- שלב הטעינה -->`).
  - Preserved 100% Minor-release backward compatibility with `v1.14.2` projects: `missing-fence-language` and `placeholder-in-complete-file` emit non-blocking `[WARN]` entries (`exit 0`) by default and are promoted to blocking `issues` (`exit 1`) via `--strict-guides`.
- **Expanded Evals, Regression & Installed-Project Upgrade Tests (`evals.json`, `golden-eval-responses.json`, `scripts/Run-Evals.py`, `tests/upgrade/test_upgrade.py`):**
  - Added 6 companion-skill evals (50/50 total), Section 15 regression checks (including CLI subprocess exit-code `0` vs `1` tests on legacy `v1.14.2` guides, nested heading exit, `<!-- [COMPLETE-FILE] -->`, spaced/corrupt image validation, `<bdi dir="rtl">` Hebrew comment wrapping, `.code-block-short`, and dual-engine `embed_images()` parity), and 2 new `test_upgrade.py` checks (`installed-scripts-match-template` and `installed-validator-compat-and-strict`, 13/13 total).

### Fixed
- **Dual-Engine PDF Highlighting, Hebrew Comment BiDi & Print Readability (`Export-Docs-Pdfs.py` / `Generate-Learning-Book-Pdf.py` & companion scripts):**
  - Unified both PDF engines on standalone `_NEW_MARKER_RE` matching, closed-pair-only `_extract_highlight_ranges()` (so literal `"[NEW-START]"` strings and unclosed markers fail safe), balanced multi-line Pygments `<span>` line splitting (`_split_pygments_lines_balanced()`), `.code-hl-legend` (`ממורקר = הקוד החדש בשלב זה`), `print-color-adjust: exact`, `.code-block-short` (`<= 12` lines `break-inside: avoid`), `orphans`/`widows`, HTML-escaped `.code-lang`, and clean `fence` + `code_block` renderer overrides (eliminating redundant `<pre><code>` wrappers).
  - Wrapped Hebrew comment bodies in `<bdi dir="rtl">` while keeping delimiters (`//`, `/*`, `*/`, `<!--`, `-->`) outside `<bdi>`, and disabled code font ligatures (`font-variant-ligatures: none`) so ASCII syntax tokens (`<!--`, `-->`, `==`, `=>`) render literally for high-school students.
  - Fixed `embed_images()` in both `Export-Docs-Pdfs.py` and `Generate-Learning-Book-Pdf.py` to decode URL-encoded paths (`unquote(html.unescape(src))`), resolve relative paths cleanly, and emit `image/svg+xml` for SVG assets so image filenames containing spaces render reliably in both standalone and unified book PDFs.

### Teacher Upgrade Action
- Run `Install-Skill.ps1 -Target Project -ProjectPath <path> -Upgrade` (or `Install-Skill.sh Project <path> --upgrade`) to refresh `maui-step-guide-author`, `Export-Docs-Pdfs.py`, `Generate-Learning-Book-Pdf.py`, and `Validate-Learning-Book.py`.
- **Zero Breaking Changes:** Existing `v1.14.2` guides continue to pass `Validate-Learning-Book.py` with exit code `0` (emitting non-blocking `[WARN]` notices for bare code fences or placeholders in complete-file sections). For newly authored chapters, pass `--strict-guides` to enforce strict guide linting.

---

## [1.14.2] - 2027-01-01

### Fixed
- **Junction Classification with `[ManyToOne]` Navigations (`Generate-Architecture-Diagrams.py` & companion `generate_architecture_diagrams.py`):**
  - Tightened `is_junction` in `scan_erd_entities()` so regular multi-FK business entities that carry domain columns plus `[ManyToOne]` navigation properties (e.g., `Rating` with `Id`, `CourseId`, `StudentId`, `Stars`, `[ManyToOne] Course`, `[ManyToOne] Student`) are classified as `צד ה-N (רבים)` rather than `טבלת גישור (Junction)`. Junction classification now strictly requires `[ManyToMany(typeof(Entity))]`, a composite PK across `>= 2` FKs, or `>= 2` distinct parent FKs with zero extra business columns (`non_key_count == 0`).
- **Per-Section Non-Playwright Chrome/Edge CLI Fallback (`Generate-Architecture-Diagrams.py` & companion `generate_architecture_diagrams.py`):**
  - Replaced the repeated full-page top screenshot in the non-Playwright Chrome CLI fallback with `capture_diagram_images_chrome_cli()`, which extracts each diagram block (`architecture-overview`, `screen-flow`, `uml-diagram`, `erd-diagram`) into an isolated temporary HTML document, measures its exact rendered `.card` height after `drawErdLinks()` completes, and captures an individually framed 2x retina PNG (`1440px` wide for Overview/Flow/UML, `1100px` wide for ERD).
- **ERD Visual Polish (`drawErdLinks()`):**
  - Kept self-referencing loop pills (`ParentId (1:N)`) anchored on their own card's side of the corridor and checked all dashed leader lines against card bounding boxes (routing orthogonally around cards or omitting blocked leaders, rendered behind connectors/pills) so leader lines never cross card text.
  - Increased clearance between `0..N`/`1` cardinality text and the hollow circle on consecutive FK rows.

### Added
- **Expanded Regression Coverage (`scripts/Run-Evals.py`):**
  - Extended test `12c` to include a `Rating` entity (`2` FKs + `Stars` + `2` `[ManyToOne]` navigations -> 8 entities, 9 edges), assert 4 distinct SHA-256 PNG hashes across all generated diagrams, and directly verify `capture_diagram_images_chrome_cli()` produces 4 distinct per-section PNGs with full ERD height.

### Teacher Upgrade Action
- Run `Install-Skill.ps1 -Target Project -ProjectPath <path> -Upgrade` (or `Install-Skill.sh Project <path> --upgrade`) to refresh `Generate-Architecture-Diagrams.py` and `maui-step-guide-author`.

---

## [1.14.1] - 2027-01-01

### Fixed
- **Shared PK/FK `1:1` Relationship Detection (`Generate-Architecture-Diagrams.py` & companion `generate_architecture_diagrams.py`):**
  - Updated `scan_erd_entities()` to evaluate `[PrimaryKey]` and `[ForeignKey(typeof(...))]` independently across both comma-separated (`[PrimaryKey, ForeignKey(typeof(Student))]`) and stacked attribute syntax, emit a combined `PK/FK` badge with dual row highlighting (`.row-hi-pk-fk`, `.badge-pk-fk`) and both `data-erd-pk` and `data-erd-fk-*` attributes, detect `1:1` cardinality for sole shared PK/FK columns and `[OneToOne]` pairs, and emit `PK,FK` + `||--||` in `Architecture-ERD.mmd`.
- **Collision-Free ERD Labels, Self-Referencing Loops & Print-Width Capture (`Generate-Architecture-Diagrams.py` & companion `generate_architecture_diagrams.py`):**
  - Rebuilt `drawErdLinks()` with a multi-pass orthogonal router and bounding-box collision solver that eliminates pill-to-pill, pill-to-card, and pill-to-marker overlaps across desktop (`1440px`), print/PDF (`1100px`), and narrow (`780px`) widths, reserves a dedicated right routing corridor in single-column layouts, routes around intermediate cards via horizontal row gaps, separates adjacent Crow's-Foot marker labels on consecutive FK rows, and re-runs on `resize` and `beforeprint`.
  - Added purple Crow's-Foot U-loop connectors for self-referencing FKs (e.g. `Category.ParentId -> Category.Id`) so every legend relationship pill matches an actual diagram connector.
  - Captured `Architecture-ERD.png` at `1100px` print width with slightly larger pill and cardinality typography so relationship labels and `0..N`/`1` markers remain crisp in portrait A4 Learning Books.
- **Accurate Junction Table Classification (`Generate-Architecture-Diagrams.py` & companion `generate_architecture_diagrams.py`):**
  - Refined `is_junction` so regular multi-FK business entities (e.g. `Lesson` with `CourseId` + `TeacherId` + domain columns) are classified as `צד ה-N (רבים)` rather than `טבלת גישור (Junction)`; Junction classification now requires `[ManyToMany(typeof(Entity))]`, a composite PK across `>= 2` FKs, `>= 2` FKs with zero extra business columns, or `>= 2` `[ManyToOne]` navigations to distinct parent FKs.
- **Non-Playwright Chrome CLI Fallback (`Generate-Architecture-Diagrams.py` & companion `generate_architecture_diagrams.py`):**
  - Included `Architecture-Overview.png` and `Architecture-ERD.png` (when ERD entities exist) in the headless Chrome CLI fallback loop alongside `Screen-Flow.png` and `Architecture-UML.png`.

### Added
- **Redundant `SQLitePCLRaw.bundle_green` Warning (`Validate-Maui-Version.ps1` & `Validate-Maui-Version.sh`):**
  - Emits a non-blocking `[REDUNDANT NUGET WARNING]` when `<PackageReference Include="SQLitePCLRaw.bundle_green" ... />` appears alongside `sqlite-net-pcl >= 1.11.0`, advising removal via `dotnet remove package SQLitePCLRaw.bundle_green`.
- **ERD & Validator Regression Tests (`scripts/Run-Evals.py`):**
  - Expanded test `12c` with a 7-entity schema (`Teacher`, `Course`, `Student`, `Enrollment`, `StudentProfile`, `Lesson`, `Category`) verifying deterministic HTML/Mermaid outputs and Playwright multi-viewport (`1440px`, `1100px`, `780px`) zero-collision layout assertions, plus cross-platform tests for the `Validate-Maui-Version` `SQLitePCLRaw.bundle_green` warning.

### Teacher Upgrade Action
- Run `Install-Skill.ps1 -Target Project -ProjectPath <path> -Upgrade` (or `Install-Skill.sh Project <path> --upgrade`) to refresh `Generate-Architecture-Diagrams.py`, `Validate-Maui-Version.*`, and `maui-step-guide-author`.
- **Projects upgraded from v1.13.x:** If your `.csproj` still contains `<PackageReference Include="SQLitePCLRaw.bundle_green" ... />` alongside `sqlite-net-pcl >= 1.11.x`, remove it (`dotnet remove package SQLitePCLRaw.bundle_green`) to avoid Android `XA4301` duplicate `libe_sqlite3.so` warnings, `NU1903` audit warnings, and a SQLite engine downgrade.

---

## [1.14.0] - 2027-01-01

### Added
- **Automatic Crow's-Foot SVG ERD Relationship Connectors (`Generate-Architecture-Diagrams.py` & companion `generate_architecture_diagrams.py`):**
  - Upgraded `build_visual_erd_html()` with an automatic SVG overlay that routes orthogonal Crow's-Foot connectors directly between entity cards (`||` double-bar on the `1` / PK side, `o<` three-prong + hollow circle on the `0..N` / FK side, `||` for `1:1`), relationship label pills (`<fkCol> (1:N)`), PK/FK row highlighting, and a Crow's-Foot legend strip.
  - Updated `scan_erd_entities()` to preserve all PK and FK columns (keeping up to 10 columns) and detect `[OneToOne]` vs `1:N` cardinality.
  - Added `## 3. תרשים ישויות וקשרים (ERD)` section to `Architecture-Diagram-Prompts.md` when SQLite entity models are present.
- **7 Lazy-Loaded Visual Reference Diagrams (`maui-step-guide-author/references/examples/ref-01..07.png`):**
  - Added curated visual benchmarks covering Crow's-Foot ERD, multi-state graphics anatomy, physics/behavior tuning, MVVM lifecycle loop, binding/converter anatomy, real-time sequence flow, and AI JSON-to-UI mapping.
  - Updated `references/html-mockup-guide.md` with the Lazy-Loaded Visual Reference Gallery table, SVG RTL isolation rules (`direction="ltr"` on English/code `<text>` elements inside `<svg>`), and mandatory Vision self-check (`read_file`) before embedding generated PNGs.
- **4-Stage High-School Chapter Decomposition (`maui-step-guide-author/SKILL.md` & `references/guide-template.md`):**
  - Standardized core chapter authoring as: (1) visual diagram *before* code → (2) micro-part code snippets with inline Hebrew comments + **"שיקול עיצובי"** callouts → (3) **"מה קורה אם אשנה את הערכים? (מעבדת ניסויים)"** parameter-tuning table → (4) complete assembled file (no `/* ... */` omissions) + explicit wiring (`MauiAppBuilderExtensions`, `AppShell`, `AndroidManifest`, `dotnet add package`) + verification + `Checkpoint`.
  - Required **actual C# types** (`int`, `double`, `string`, `bool`, `ICommand`, `Task`, etc.) in every class member table instead of generic `"Property"` / `"Field"` / `"Method"` labels.

### Changed
- **Removed Unnecessary `SQLitePCLRaw.bundle_green` Baseline (`maui-specialist-guardrails.md`, `Validate-Maui-Version.ps1`, `Validate-Maui-Version.sh`):**
  - `sqlite-net-pcl` (`>= 1.11.285`) already pulls its required SQLitePCLRaw dependency transitively; explicit `SQLitePCLRaw.bundle_green` is no longer recommended or required (avoids Android `XA4301` duplicate `libe_sqlite3.so` warnings and NuGet audit warnings).

### Fixed
- **Windows `LINK_GOTOR` Leading-Slash Relative PDF Links (`Export-Docs-Pdfs.py`, `Generate-Learning-Book-Pdf.py` & companion copies):**
  - Stripped leading `/` before Windows drive letters in `LINK_GOTOR` / `LINK_LAUNCH` annotations (e.g. `/C:/Users/...`) and handled drive letters in `parsed.netloc` for `file://C:/...` URIs inside `fix_relative_pdf_links()`, fixing broken relative PDF links on Windows.

### Teacher Upgrade Action
- Run `Install-Skill.ps1 -Target Project -ProjectPath <path> -Upgrade` (or `Install-Skill.sh Project <path> --upgrade`) to refresh `Generate-Architecture-Diagrams.py`, `Validate-Maui-Version.*`, and the updated `maui-step-guide-author` companion skill with `references/examples/`.

---

## [1.13.2] - 2026-12-31

### Fixed
- **ERD Entity Scanner Supports sealed / bstract / sealed partial Classes (Generate-Architecture-Diagrams.py & companion generate_architecture_diagrams.py):**
  - Updated `scan_erd_entities()` regex from `\bpublic\s+(?:partial\s+)?class\b` to `\bpublic\s+(?:(?:partial|sealed|abstract)\s+)*class\b` so SQLite / SQLiteNetExtensions entity models declared as public sealed class (e.g. PlayerProfileEntity, MatchRecordEntity) are automatically detected and rendered into Architecture-ERD.mmd and Architecture-ERD.png.

### Teacher Upgrade Action
- Run Install-Skill.ps1 -Target Project -ProjectPath <path> -Upgrade (or Install-Skill.sh Project <path> --upgrade) to refresh Generate-Architecture-Diagrams.py.

---
## [1.13.1] - 2026-12-31

### Added
- **Internal Cross-Document Link Rewriting & Validation (`Export-Docs-Pdfs.py`, `Generate-Learning-Book-Pdf.py`, `Validate-Learning-Book.py` & companion copies):**
  - Added `rewrite_internal_doc_links()` so Markdown links referencing `.md` guides, `Learning/Guides/*.md`, `Learning/Diagrams/*.html`, or sibling docs are automatically rewritten to valid relative `.html` targets in published HTML files and relative `.pdf` targets in compiled PDFs under `<MauiProjectDir>/Docs/`.
  - Added `validate_internal_doc_links()` across `MAUI-Learning-Book.{html,pdf}` and all standalone files under `<MauiProjectDir>/Docs/Guides/` and `<MauiProjectDir>/Docs/Diagrams/`, blocking `internal-md-link`, `old-learning-link`, `absolute-file-link`, and `broken-internal-link`.
  - Fixed `Generate-Learning-Book-Pdf.py` `fix_relative_pdf_links()` so local `file://` `.pdf` links are always normalized relative to `Docs/` even if the target path changed.
  - Extended `Run-Evals.py` test `12d` to verify both automatic link rewriting and negative detection of all four bad internal link kinds.

### Teacher Upgrade Action
- Run `Install-Skill.ps1 -Target Project -ProjectPath <path> -Upgrade` (or `Install-Skill.sh Project <path> --upgrade`) to refresh `Export-Docs-Pdfs.py`, `Generate-Learning-Book-Pdf.py`, and `Validate-Learning-Book.py`, then re-run PDF generation.

---

## [1.13.0] - 2026-12-31

### Changed
- **Finished Docs Output inside MAUI Project Tree (`<MauiProjectDir>/Docs/{Guides,Diagrams}`):**
  - `Install-Skill.ps1/.sh` and `Setup-Skills.ps1/.sh` now detect the main `.NET MAUI` `.csproj` directory (`<UseMaui>true</UseMaui>` or `Microsoft.Maui.Controls`, skipping `*.Tests`) and create `<MauiProjectDir>/Docs/`, `<MauiProjectDir>/Docs/Guides/`, and `<MauiProjectDir>/Docs/Diagrams/` alongside `Views/` and `ViewModels/`. The `Learning/` directory at the solution root remains unchanged.
  - `Export-Docs-Pdfs.py` (and companion `export_docs_pdfs.py`) now defaults `--output-dir` to `<MauiProjectDir>/Docs`, writes both **PDF and self-contained HTML** for every `Learning/Guides/*.md` into `<MauiProjectDir>/Docs/Guides/<stem>.{pdf,html}`, and copies/renders every `Learning/Diagrams/*.html` into `<MauiProjectDir>/Docs/Diagrams/<stem>.{pdf,html}` (plus `--include-mockups` into `Docs/Mockups/`).
  - `Generate-Learning-Book-Pdf.py` (and companion `generate_book_pdf.py`) now saves both `MAUI-Learning-Book.pdf` and `MAUI-Learning-Book.html` directly inside `<MauiProjectDir>/Docs/` instead of saving the HTML inside `Learning/`.
  - `Validate-Learning-Book.ps1/.sh/.py` (and companion `validate_learning_book.py`) now resolve `<MauiProjectDir>/Docs/MAUI-Learning-Book.{pdf,html}` by default and support nested MAUI project layouts when `--project-root` is omitted.
  - Updated `Run-Evals.py` test `12d` to verify nested `<MauiProjectDir>/Docs/Guides/*.{pdf,html}` and `<MauiProjectDir>/Docs/Diagrams/*.{pdf,html}` outputs.

### Teacher Upgrade Action
- Run `Install-Skill.ps1 -Target Project -ProjectPath <path> -Upgrade` (or `Install-Skill.sh Project <path> --upgrade`) to create `<MauiProjectDir>/Docs/Guides` and `<MauiProjectDir>/Docs/Diagrams` and refresh `Export-Docs-Pdfs.py`, `Generate-Learning-Book-Pdf.py`, and `Validate-Learning-Book.*`. Re-run `Generate-Learning-Book-Pdf` / `Export-Docs-Pdfs` to publish the PDF and HTML guides into `<MauiProjectDir>/Docs/`. Existing `Learning/` files are preserved.

---

## [1.12.0] - 2026-12-18

### Added
- **Cumulative Help Cap & Checkpoint Correctness Gate (`skills/maui-k12-baton-workflow/SKILL.md`, `project-template/AGENTS.md`, `Current-Phase.md`, `Setup-Skills.ps1/.sh`):**
  - Enforced a simple cumulative Level 5–6 cap of **6 substantive lines per student-owned `TODO`** and **12 substantive lines per slice** (one statement = one substantive line; does not reset on rephrasing, new chat, or pre-splitting into small `TODO`s; slice cap resets only on a newly approved slice in `PLAN_CONFIRMATION`).
  - Added `Help ledger` tracking in `Learning/Current-Phase.md` (`TODO | Level 5-6 lines: N/6 (slice: M/12) | Checkpoint: pending/passed/failed`) and blocked revealing new fragments while a previous checkpoint is `pending`.
  - Restricted the 2-attempt automatic escalation exit rule strictly to **Levels 1–4**: at Levels 5–6, a failed/vague checkpoint answer de-escalates to a **Level 3** mini lesson (no new code); two consecutive failures stop Level 5–6 help for that `TODO` and require an unrelated-domain worked example + independent transfer task.
  - Added a **Transfer Gate** for `TODO`s that hit their Level 5–6 cap or triggered a 2-failure stop (requiring one small independent transfer change before advancing to `CODE_LEARNING_REVIEWER`), plus 4 new deterministic evals (`44/44` total) and 30 live adversarial test scenarios in `tests/adversarial-scenarios.json` (excluded from student/teacher release ZIPs).
- **Approved-Stack NuGet Validator (`Scripts/Validate-Packages.py`, `.ps1`, `.sh`):** Static check over all `.csproj` and `Directory.Packages.props` files rejecting disallowed data-access packages (EF Core, Dapper, LiteDB, `System.Data.SQLite`, Realm, MongoDB, NHibernate, OrmLite, `linq2db`) and rejecting `CommunityToolkit.Mvvm` when `WeakReferenceMessenger` is not used in the project (while permitting `sqlite-net-pcl`, `SQLiteNetExtensions`, `Microsoft.Data.Sqlite`, `CommunityToolkit.Maui`, and `CommunityToolkit.Mvvm` when used for `WeakReferenceMessenger`).
- **Blocking Async Detection (`Validate-Maui-ObsoleteApis.ps1/.sh`):** Flags `.Wait()`, `GetAwaiter().GetResult()`, `*Async().Result`, and `task.Result` with a rule-scoped opt-out (`// maui-validator: allow-blocking-async`) that never bypasses API-key or MVVM checks.
- **Bagrut Declaration Cross-Check (`Validate-Bagrut-Compliance.py` & companion copy):** Cross-checks every `IMPLEMENTED` entry against existing project files/classes and validates `DB-Local` (`sqlite-net-pcl` / `Microsoft.Data.Sqlite`) and `DB-Remote-Sync` (`Firestore` / `Firebase` / `HttpClient` / `SignalR` / `Supabase` / `Appwrite`) markers (warning in progress mode, error in `--submission-ready`).

### Changed
- **Approved SQLite Policy (`maui-specialist-guardrails.md`, `project-template/AGENTS.md`, `CLAUDE.md`):** Explicitly allowed **`Microsoft.Data.Sqlite`** (official Microsoft ADO.NET SQLite provider with async parameterized queries) alongside `sqlite-net-pcl` (+ additive `SQLiteNetExtensions`).
- **Release ZIP Exclusions (`scripts/Build-Release-Zip.py`):** Excluded `tests/` (including `tests/adversarial-scenarios.json` and `tests/upgrade/`) from student/teacher release archives.

### Teacher Upgrade Action
- Run `Install-Skill.ps1 -Target Project -ProjectPath <path> -Upgrade` (or `Install-Skill.sh Project <path> --upgrade`) to add `Scripts/Validate-Packages.ps1/.sh/.py`, refresh `SKILL.md` and validators, and merge `AGENTS.md.new` if desired. Existing student `Learning/Current-Phase.md` files are preserved.

---

## [1.11.0] - 2026-12-16

### Added
- **Cross-Platform Individual Guide & Diagram PDF Exporter (`Scripts/Export-Docs-Pdfs.py`, `Export-Docs-Pdfs.ps1`, `Export-Docs-Pdfs.sh`, mirrored from `companion-skills/.../scripts/export_docs_pdfs.py`):** Generic, zero-hardcoding exporter for Windows, macOS, and Linux that exports every `Learning/Guides/*.md` (with dynamic cover page auto-detected from `.csproj`, `phone-shot` portrait framing for `*-live.png`/`*-android.png`, `<pre class="code-diff">` + `<mark>` diff highlighting, table identifier wrapping `.code-nowrap`/`.code-wrap`, and raw Mermaid stripping) and standalone `Learning/Diagrams/*.html` (plus `Learning/Mockups/*.html` via `--include-mockups`) into individual PDFs in `Docs/`. Uses `PyMuPDF` (`fitz`, already in `Learning-Book-Requirements.txt`) to convert relative `.pdf` links to clickable `LINK_URI` annotations and writes via temp staging files for Windows `PermissionError` safety.
- **Live Playwright Regression Test (`12d` in `scripts/Run-Evals.py`):** Verifies `Export-Docs-Pdfs.py` exports both Markdown guides (with `<mark>` diffs, wide tables, and Mermaid stripping) and standalone HTML diagrams cleanly into `Docs/*.pdf`.

### Changed
- **Visual Design Language Upgrade in `Generate-Architecture-Diagrams.py` (`generate_architecture_diagrams.py`):**
  - Rich gradient UML card headers with white text (`linear-gradient(135deg, ...)` per architectural layer: Views, ViewModels, Base, Interface, Services, Models, DTOs).
  - Semantic member coloring inside UML cards (blue `: BaseClass` tags, purple `*Command` highlights, teal method signatures).
  - Side-by-side dashed sub-boxes in Swimlane 4 separating Domain Models (blue) from Query/Transfer DTOs (amber) when both exist.
  - Unified `.canvas` card styling (`Assistant` + `Fira Code` fonts, centered `24px` headings, subtle gradient frame) and polished `Architecture-Overview.png` layout with amber DI Container and emerald Unit Tests sidebars.

### Teacher Upgrade Action
- Run `Install-Skill.ps1 -Target Project -ProjectPath <path> -Upgrade` (or `Install-Skill.sh Project <path> --upgrade`) to add `Scripts/Export-Docs-Pdfs.ps1/.sh/.py` and refresh `Scripts/Generate-Architecture-Diagrams.py`. No manual changes to student `Learning/` files are required.

---

## [1.10.0] - 2026-12-14

### Added
- **Automatic Visual ERD Generator (`Generate-Architecture-Diagrams.py`, `Generate-Learning-Book-Pdf.py`, `Validate-Learning-Book.py`):** Scans SQLite / `SQLiteNetExtensions` model attributes (`[Table]`, `[PrimaryKey]`, `[AutoIncrement]`, `[NotNull]`, `[Unique]`, `[ForeignKey]`, `[OneToMany]`, `[ManyToOne]`, `[ManyToMany]`, `[OneToOne]`) to generate both `Learning/Diagrams/Architecture-ERD.mmd` and a publication-ready visual **`Learning/Images/Architecture-ERD.png`** (color-coded entity cards, `PK`/`FK`/`NN`/`UQ`/`COL` badges, `Navigation` section, `Junction` table detection, relationship strip, and 3 explanatory cards) and auto-embeds it into `Docs/MAUI-Learning-Book.pdf` with `diagram-aspect-ratio-risk` validation.
- **3-Lane Color-Coded Data Flow & Cross-Cutting Overview Templates (`html-mockup-guide.md` & `maui-step-guide-author/SKILL.md`):** Added ready-to-use HTML/CSS templates for 3-lane Data Flow sequence diagrams (`UI & Data` purple right, `Service / C#` indigo middle with yellow local execution, `External AI / DB / API` green left, 2-color split bridges with LTR-isolated arrows, numbered steps, and separation takeaway) and Cross-Cutting Architecture Overview diagrams (`--viewport-width 1120`).
- **Enriched `Screen-Flow.png` (`Generate-Architecture-Diagrams.py`):** Upgraded screen cards with color-coded headers, ViewModel pills, scanned ViewModel commands/properties, and a bottom shared DI services strip.

### Fixed
- **Clean Generics & Interface/Protected Member Scanning in `UML Swimlanes` (`Generate-Architecture-Diagrams.py`):** Fixed Mermaid tilde (`Task~string?~`) leakage into HTML UML cards (now renders clean `Task<string?>` in HTML while keeping `~` only in `.mmd`), and expanded class scanning to capture `interface` methods/properties, `protected` methods (such as `OnPropertyChanged`), and private DI fields with clear role badges (`View`, `VM`, `Base`, `<<Interface>>`, `DTO`).

### Teacher Upgrade Action
- Run `Install-Skill.ps1 -Target Project -ProjectPath <path> -Upgrade` (or `Install-Skill.sh Project <path> --upgrade`) and re-run `Generate-Architecture-Diagrams.py` + `Generate-Learning-Book-Pdf.py` to generate the upgraded UML, Screen Flow, and ERD diagrams.

---

## [1.9.3] - 2026-12-12

### Fixed
- **Stage 1 (`PLANNING_COACH`) Exit Contract & Bypass Handling (`SKILL.md`, `references/student-capability-gates.md`, `project-template/AGENTS.md`, `CLAUDE.md`):** Added an explicit `Stage 1 Exit Contract` prohibiting advancing out of `PLANNING_COACH` on vague/non-committal replies (`"yes"`, `"כן"`, `"סבבה"`, `"לא משנה לי"`, `"תבחר אתה"`) and forbidding the agent from inventing or suggesting app topics for the student (the student must present their own topic; the agent may then point out weaknesses, gaps, or scope/Bagrut risks in their idea). Added Stage 1 to `Bypass Response Handling` and brought `PLANNING_COACH` into the strict `1-to-1 Question Coverage Check`.
- **Stage 2 (`PLAN_CONFIRMATION`) Re-Approval Exit Contract (`SKILL.md`, `project-template/AGENTS.md`, `CLAUDE.md`):** Tightened Stage 2 so that when a student corrects the proposed plan (e.g., switching to cloud storage), the agent updates the plan, **remains in `PLAN_CONFIRMATION` (`Status: PLAN_APPROVAL_PENDING`)**, and waits for explicit approval of the updated plan instead of jumping to `CONCEPT_TUTOR` in the same turn.
- **2 New Deterministic Evals (`40/40` Total):** Added `stage-1-refuses-vague-yes-and-requires-student-topic` and `stage-2-correction-stays-in-plan-confirmation-for-reapproval` to `evals.json` and `scripts/golden-eval-responses.json`.

### Teacher Upgrade Action
- Run `Install-Skill.ps1 -Target Project -ProjectPath <path> -Upgrade` (or `Install-Skill.sh Project <path> --upgrade`) on student projects and merge `AGENTS.md.new` if desired.

---

## [1.9.2] - 2026-12-09

### Fixed
- **Cross-File Consistency (`project-template/AGENTS.md`, `CLAUDE.md`, `project-template/.agents/templates/phase-status-template.md`):** Synchronized all three secondary instruction/template files with the `v1.9.1` rules in `SKILL.md` and `references/student-capability-gates.md`:
  - Removed `"I do not know"` from bypass-attempt phrasing and added the diagnostic repeated-`"I do not know"` guidance.
  - Added the explicit Exit-Contract transition clarification (`CONCEPT_TUTOR -> OWNERSHIP_NEGOTIATOR` and `CODE_LEARNING_REVIEWER -> VERIFICATION_AUDITOR` count as one stage; skipping stages remains forbidden) to `project-template/AGENTS.md` and `CLAUDE.md`.
  - Noted that bypass phrases are illustrative examples only and that the underlying authority, evidence, and single-stage rules govern novel phrasings.

### Teacher Upgrade Action
- Run `Install-Skill.ps1 -Target Project -ProjectPath <path> -Upgrade` (or `Install-Skill.sh Project <path> --upgrade`) and merge `AGENTS.md.new` into `AGENTS.md` if you want the updated wording in existing student projects.

---

## [1.9.1] - 2026-12-09

### Changed
- **Diagnostic Handling of Repeated `"I do not know"` Replies (`SKILL.md` & `references/student-capability-gates.md`):** Separated `"I do not know"` / `"אני לא יודע"` from bypass-attempt labels. On the first `"I do not know"`, apply the Graduated Help Ladder normally; on a repeated `"I do not know"`, ask the student to state what they *do* understand so far and which exact word, line, or step is blocking them instead of guessing or assuming evasion.
- **Clarified Single-Stage Stop vs. Explicit Exit-Contract Transitions (`SKILL.md`):** Explicitly stated that closing a stage's Exit Contract (with verified student evidence) and opening the immediately following stage in the same response counts as a valid single-stage response **only** where the Exit Contract permits it (`CONCEPT_TUTOR -> OWNERSHIP_NEGOTIATOR` and `CODE_LEARNING_REVIEWER -> VERIFICATION_AUDITOR`), while skipping stages remains forbidden.
- **Non-Exhaustive Bypass Examples Clarification (`SKILL.md` & `references/student-capability-gates.md`):** Explicitly clarified that listed bypass phrases are illustrative examples only and that the underlying authority, evidence, and single-stage rules govern any novel student phrasing.

### Teacher Upgrade Action
- Run `Install-Skill.ps1 -Target Project -ProjectPath <path> -Upgrade` (or `Install-Skill.sh Project <path> --upgrade`) to refresh `.agents/skills/maui-k12-baton-workflow/`; no manual edits to student `Learning/` files are required.

---

## [1.9.0] - 2026-12-09

### Added
- **4-Swimlane Horizontal UML, Dedicated SVG `Screen-Flow.png` & Dedicated `Architecture-Overview.png` (`Generate-Architecture-Diagrams.py`):** Removed raw Mermaid `<pre>` blocks from all captured PNG containers (keeping `.mmd` sources strictly in `Learning/Diagrams/`). Grouped scanned C# types into 4 horizontal color-coded swimlanes (`Views` Indigo, `ViewModels` Purple, `Services/Constants/DI` Teal, `Models` Blue / `DTOs` Amber) at `1360px` width with inter-layer flow bands (`Data Binding & ICommand`, `DI Injection`, `ORM / SQL / API`) and an LTR-isolated bottom legend. Added a dedicated SVG tree `Screen-Flow.png` (`AppShell` -> screen cards + ViewModels) and a dedicated 4-layer `Architecture-Overview.png` with a DI Container + xUnit v3 side column.
- **Configurable Non-Overlapping Footer (`--footer-text` in `Generate-Learning-Book-Pdf.py`):** Added optional `--footer-text` CLI flag injected cleanly into `@page { @bottom-left }` CSS with zero double-footer overlap.
- **New Regression Guards (`Validate-Learning-Book.py`):** Added `table-over-shrunk` (fails if any table is scaled below `zoom < 0.85` for A4 print) and `diagram-aspect-ratio-risk` (fails if `Architecture-UML*.png` or `Architecture-Overview*.png` exceeds `naturalHeight / naturalWidth > 1.6`, while leaving portrait mobile screenshots unaffected).

### Fixed
- **Table Over-Shrinking (`zoom: 0.56`) in `Generate-Learning-Book-Pdf.py`:** Scoped `white-space: nowrap` (`.code-nowrap`) strictly to short single-token code identifiers (`!/\s/.test(txt) && txt.length <= 32`) and applied `.code-wrap` (`white-space: normal; overflow-wrap: break-word;`) to long multi-word code expressions inside tables so tables stay at full readable size (`zoom >= 0.85`).

### Teacher Upgrade Action
- Run `Install-Skill.ps1 -Target Project -ProjectPath <path> -Upgrade` (or `Install-Skill.sh Project <path> --upgrade`) and re-run `Generate-Architecture-Diagrams.py` + `Generate-Learning-Book-Pdf.py` to refresh visual PNGs and table sizing.

---

## [1.8.1] - 2026-12-09

### Fixed
- **Windows PowerShell 5.1-under-PowerShell 7 `Get-FileHash` Failure (`scripts/Install-Skill.ps1`):** Replaced `Get-FileHash` (which fails with `CommandNotFoundException` when `powershell.exe` 5.1 inherits a PowerShell 7 `PSModulePath`, such as on GitHub Actions `windows-latest` or VS Code `pwsh` terminals) with a self-contained .NET `Get-Sha256Hex` helper using `[System.Security.Cryptography.SHA256]::Create()`.

### Teacher Upgrade Action
- No manual action required; simply re-run `Install-Skill.ps1 -Upgrade` if upgrading from a PowerShell 7 / VS Code terminal.

---

## [1.8.0] - 2026-12-09

### Added
- **Dedicated Class Member Tables Before Code & `<mark>` Diff Highlighting (`guide-template.md` & `Generate-Learning-Book-Pdf.py`):** Required every class in student guides to have its own dedicated member table (`### שדות, תכונות ופעולות ב-<ClassName>`) placed **above** its code block (never merged across classes or placed after code), and standardized edits to existing files on `<mark>...</mark>` inside print-safe `<pre>` blocks (with `white-space: pre-wrap; overflow-wrap: anywhere;` and warm `#fef08a` print-safe highlight styling).
- **RTL Arrow Safety, High-Contrast Light Theme & Standalone Print CSS (`html-mockup-guide.md`):** Added mandatory `direction: ltr; unicode-bidi: isolate;` rules for arrows and English transition labels inside `dir="rtl"` HTML diagrams, standardized diagram panels on high-contrast light `#f8fafc` backgrounds for PDF readability, and added `@media print` A4 rules for wide standalone HTML diagrams.
- **Relative Cross-PDF Link Normalization (`LINK_URI`) & Windows PDF Lock Handling (`Generate-Learning-Book-Pdf.py`):** Renders PDFs to a temporary directory first (catching Windows `PermissionError` / `WinError 32` with a clear message if the target PDF is open in a viewer) and post-processes local `file://` / `LINK_GOTOR` `.pdf` links into clickable relative `LINK_URI` annotations via PyMuPDF.
- **Avoid Hardcoding Volatile Vendor Key Prefixes (`maui-specialist-guardrails.md`):** Documented that app validators and assignments must not hardcode vendor key prefixes like `StartsWith("AIza")` (newer Google keys may use `AQ.` or other prefixes) and should validate meaningful invariants instead.

### Changed
- **Clean Visual-Only Diagram Auto-Embedding & Zero Test-Class UML Clutter (`Generate-Learning-Book-Pdf.py` & `Generate-Architecture-Diagrams.py`):** `Generate-Learning-Book-Pdf.py` no longer auto-appends `Architecture-Diagram-Prompts.md` into the PDF and embeds only clean visual PNG diagrams (`Architecture-Overview.png`, `Screen-Flow.png`, `Architecture-UML*.png`) once (preventing duplication). `Generate-Architecture-Diagrams.py` now excludes `*.Tests`, `Tests/`, `Fakes/`, and `*Tests.cs` from architecture UML class diagrams.

### Teacher Upgrade Action
- Run `Install-Skill.ps1 -Target Project -ProjectPath <path> -Upgrade` (or `Install-Skill.sh Project <path> --upgrade`) on existing projects to receive the updated guide templates and PDF/UML scripts; no manual edits to student `Learning/` files are required.

---

## [1.7.0] - 2026-12-09

### Added
- **Upgraded `Graduated Help Ladder` (`SKILL.md`):** Distinguished **Conceptual / Architectural blockers** (escalate one level at a time with an automatic exit rule after 2 failed attempts at the same level) from **Mechanical / Environment / Syntax blockers** (allowed to jump directly to Level 3–4 to save classroom time). Added strict length and code caps (`<= 2` sentences and zero fenced code blocks in Level 1–2 while permitting inline student identifiers; `<= 4` sentences + 1 hand-traced step in Level 3; skeleton with `// TODO (Student)` in Level 4; `<= 3` lines in Level 5; `<= 6` lines per checkpoint in Level 6, with Level 5–6 staying `Practicing`).
- **Lean Slice Definition of Done (`SKILL.md` & `phase-status-template.md`):** Added `Expected behavior` (2–3 user-visible outcomes), `Edge cases` (1–2 cases), and `Verification` to `PLAN_CONFIRMATION` (with explicit permission to revise the DoD during implementation if a requirement proves infeasible).
- **Dynamic Comprehension Probes & 1-to-1 Coverage (`references/student-capability-gates.md` & `SKILL.md` Stages 3, 5, 6):** Added the 5 concrete probe types (`Trace`, `Why`, `Counterfactual`, `Failure-mode`, `Bug-localization`) grounded in actual student files and `git diff` (when available, with strict no-fabrication and `Not Assessed != inability` rules), anti-same-phrasing guidance, and 1-to-1 coverage checks for open questions and `// TODO (Student)` items so compiling code alone without probe understanding never advances mastery.
- **Factual Help & Probe Logging + Next-Slice Feedback Loop (`Student-Mastery.md`, `Current-Phase.md`, `Setup-Skills.ps1/.sh`):** Added optional, non-judgmental `Help & probe log` (`Max hint | Attempts | Probes`) to `Student-Mastery.md` and `Expected behavior & edge cases`, `Probes asked`, and `Next-slice focus` to `Current-Phase.md` (read automatically by `PLANNING_COACH` at the start of the next slice).
- **Upgrade Safety CI Workflow & 3 New Pedagogical Evals (`tests/upgrade/test_upgrade.py`, `.github/workflows/upgrade-test.yml`, `evals.json`, `Run-Evals.py`):** Added matrix CI testing (`ubuntu-latest` + `windows-latest`) proving `-Upgrade` / `--upgrade` preserves student work, added automatic template parity checks for `Student-Mastery.md` and `Current-Phase.md` against `Setup-Skills.ps1/.sh`, and added 3 new evals (`38/38` total).

### Teacher Upgrade Action
- Run `Install-Skill.ps1 -Target Project -ProjectPath <path> -Upgrade` (or `Install-Skill.sh Project <path> --upgrade`) on existing student projects. No manual migration of `Learning/Student-Mastery.md` or `Learning/Current-Phase.md` is required — the new fields (`Help & probe log`, `Next-slice focus`) are optional and backwards-compatible.

---

## [1.6.0] - 2026-12-09

### Added
- **Single Source of Truth (`VERSION`) & Version Enforcement (`scripts/Check-Version.py`):** Centralized the package version in the root `VERSION` file and added `scripts/Check-Version.py` to fail CI/releases if any version reference (`README.md`, `PACKAGE-MANIFEST.md`, companion `PACKAGE-MANIFEST.md`, `CITATION.cff`, `AGENTS.md`, `CLAUDE.md`, `project-template/AGENTS.md`, `CHANGELOG.md`, or `--tag vX.Y.Z`) drifts from `VERSION`.
- **Versioning & Breaking-Change Policy (`VERSIONING.md`):** Formally documented SemVer rules, what constitutes a breaking (`MAJOR`) change (`Learning/*.md` schema, `.agents/MAUI-Agent-Mode.json` keys/semantics, Baton stage names/protocol headers, breaking CLI/output contracts), and the unified lockstep versioning decision for `maui-step-guide-author`.
- **Dedicated Changelog (`CHANGELOG.md`):** Migrated all historical release notes (`1.2.0` through `1.5.9`) out of `PACKAGE-MANIFEST.md` into `CHANGELOG.md` with a consistent structure and a dedicated `### Teacher Upgrade Action` section per release.
- **Installed Version Tracking (`.agents/skills/.installed-version`):** Updated `scripts/Install-Skill.ps1` and `scripts/Install-Skill.sh` to read `VERSION`, record `.installed-version` in student projects (and user-wide Codex/ClaudeCode installs), display `Upgrading MAUI K12 Baton Workflow: v<old> -> v<new>` during `-Upgrade` / `--upgrade`, and emit `[MAJOR UPGRADE WARNING]` when crossing a major version boundary.
- **Automated Release Packaging & GitHub Actions Workflows (`scripts/Build-Release-Zip.py`, `.github/workflows/ci.yml`, `.github/workflows/release.yml`):** Added CI validation on push/PR and an automated tag-driven release pipeline (`v*.*.*`) that checks tag == `VERSION`, runs all evals + install/upgrade regression tests, builds a clean student-safe `.zip` (excluding `evals/` and `Set-Maui-Agent-Mode.*`) with `.sha256`, and publishes a GitHub Release with extracted `CHANGELOG.md` notes.

### Changed
- **Slimmed `PACKAGE-MANIFEST.md`:** Kept `PACKAGE-MANIFEST.md` focused on package purpose, unified lockstep version metadata, exact file inventory, student installation footprint, and pointers to `CHANGELOG.md` and `VERSIONING.md`.
- **Dynamic Version & Upgrade Testing in `scripts/Run-Evals.py`:** Updated `Run-Evals.py` to read `VERSION` dynamically, invoke `Check-Version.py`, validate `CHANGELOG.md`, and run automated install/upgrade and release-zip regression tests.

### Fixed
- Updated `companion-skills/maui-step-guide-author/README.md` to reference `Docs/MAUI-Learning-Book.pdf` (matching the `1.5.9` output folder change).

### Teacher Upgrade Action
- Run `Install-Skill.ps1 -TargetProject <path> -Upgrade` (or `Install-Skill.sh --target <path> --upgrade`) on existing student projects so `.agents/skills/.installed-version` is created and future upgrades report exact version transitions.

---

## [1.5.9] - 2026-12-07

### Added
- **Automatic Mermaid-to-PNG Rendering (`Generate-Learning-Book-Pdf.py` & `Validate-Learning-Book.py`):** Every ` ```mermaid ` code block stays editable inside `Learning/*.md`, while `Generate-Learning-Book-Pdf.py` automatically renders it into an embedded visual PNG image in the compiled HTML/PDF (using Playwright + Mermaid.js with an offline visual-card fallback) so raw Mermaid code never appears in the PDF. Added `raw-mermaid-in-pdf` validation in `Validate-Learning-Book.py`.
- **New Eval & Live Playwright Test (`35/35` Total):** Added `pdf-mermaid-rendered-as-image-and-saved-in-docs` to `evals.json`, `golden-eval-responses.json`, and `Run-Evals.py`.

### Changed
- **Clean Output Separation (`Docs/` for PDFs, `Learning/` for Markdown):** Compiled PDF learning books are now saved by default to `Docs/MAUI-Learning-Book.pdf` (auto-creating `Docs/`), while all editable Markdown sources (`MAUI-Learning-Book.md`, `Guides/*.md`, `Diagrams/*.mmd`) remain in `Learning/`. Synchronized across `Generate-Learning-Book-Pdf.py`, `Validate-Learning-Book.ps1/.sh/.py`, `SKILL.md`, `AGENTS.md`, `CLAUDE.md`, `Bagrut-Compliance.md`, and `Setup-Skills.ps1/.sh`.

### Teacher Upgrade Action
- Run `-Upgrade` / `--upgrade` on student projects and re-run `Generate-Learning-Book-Pdf` so the PDF is generated in `Docs/MAUI-Learning-Book.pdf` (you may remove any old `Learning/MAUI-Learning-Book.pdf` copy).

---

## [1.5.8] - 2026-12-07

### Added
- **UML Class & ERD Single-Page Protection (`Generate-Learning-Book-Pdf.py` & `Validate-Learning-Book.py`):** Constrained embedded UML/ERD diagrams (`.embedded-img`, `.diagram-block`, `.uml-diagram`, `.erd-diagram`, `.uml-class-card`, `.erd-entity-card`, `svg.diagram`) with `max-height: 225mm` + `break-inside: avoid` and automatic height scaling so no ERD or UML class box is sliced across two PDF pages (while multi-page `.code-block` listings remain allowed). Added `diagram-page-split-risk` validation in `Validate-Learning-Book.py`.
- **Clickable Autolinks & Link Validation (`Generate-Learning-Book-Pdf.py` & `Validate-Learning-Book.py`):** Added HTML-aware `autolink_bare_urls()` so bare URLs in prose/tables (e.g., `https://ai.google.dev/gemini-api/docs/models`, including inside parentheses) render as clickable `<a href>` links with clean LTR isolation. Added `unlinked-bare-url`, `invalid-link`, `broken-link` (HTTP reachability check, skippable via `--offline`), and `pdf-missing-link-annotations` checks in `Validate-Learning-Book.py`.
- **2 New Evals + Live Regression Tests (`34/34` Total):** Added `pdf-uml-erd-no-page-split` and `pdf-clickable-and-valid-links` to `evals.json`, `golden-eval-responses.json`, and `Run-Evals.py`.

### Teacher Upgrade Action
- Run `-Upgrade` / `--upgrade` on student projects; no manual edits to student `Learning/` files are required.

---

## [1.5.7] - 2026-12-07

### Added
- **Unified AI Standard (`Microsoft.Extensions.AI` `IChatClient` + Minimal Abstraction):** Added `https://learn.microsoft.com/en-us/dotnet/ai/microsoft-extensions-ai` alongside `https://googleapis.github.io/dotnet-genai/` across `maui-specialist-guardrails.md`, `bagrut-5u-requirements.md`, `SKILL.md`, `project-template/AGENTS.md`, `Validate-Maui-Version.ps1/.sh`, `Validate-Maui-ObsoleteApis.ps1/.sh`, and `AI-And-External-Code-Attribution.md` (`Setup-Skills.ps1/.sh`). Maps Bagrut paths `AI-1` (`ChatResponseFormat.ForJsonSchema` / `GetResponseAsync<T>`), `AI-2` (`DataContent`), and `AI-3` (`.AsBuilder().UseFunctionInvocation().Build()` + `AIFunctionFactory.Create`) directly to `IChatClient` with minimal abstraction (registering `IChatClient` directly in `RegisterServices()` without forcing unnecessary factory/wrapper layers).
- **Clean DI Extension Methods:** Standardized DI registration on `MauiAppBuilder` extension methods (`builder.RegisterServices().RegisterViewModels().RegisterViews()`).
- **Explain-Before-Code Guides & Jargon Filtering:** Updated `maui-step-guide-author/SKILL.md`, `references/guide-template.md`, and `Validate-Learning-Book.py` to require the unified `## המטרה והזרימה` opening, explain new types/concepts *before* code blocks, and block internal infrastructure terms (`MAUI-Agent-Mode.json`, `maui-k12-baton-workflow`, `@startuml`) from student guides/PDFs.

### Changed
- **`Audit-DI.ps1/.sh` Hardening:** Scans extension registration files (`this MauiAppBuilder` / `this IServiceCollection`) and excludes `static class`, `abstract class`, `enum`, `interface`, and `: Exception` types from false `[MISSING DI]` alerts.
- **Dynamic PDF Cover Upgrades:** Upgraded `Generate-Learning-Book-Pdf.py` to derive `cover-title` from the document's `# H1`, detect `Microsoft.Extensions.AI`/`OpenAI`/`Anthropic`/`OllamaSharp`, and scope architecture scanning strictly to `app_projects` (ignoring `*.Tests` Fakes).

### Fixed
- **UTF-8 BOM Handling (`Ensure-Maui-DevFlow.py/.ps1`):** Read `MauiProgram.cs` with `utf-8-sig` before injecting `#if DEBUG` `using Microsoft.Maui.DevFlow.Agent;` so no `\uFEFF` BOM character is stranded mid-file.

### Teacher Upgrade Action
- Run `-Upgrade` / `--upgrade` on student projects; no manual edits to student `Learning/` files are required.

---

## [1.5.6] - 2026-12-06

### Changed
- **Dynamic Cover Page Detection (`Generate-Learning-Book-Pdf.py`):** Replaced hardcoded cover metadata (`SQLite`, `Repository Pattern`, `C# 12`, `xUnit`, `2026`) with real project inspection (`detect_project_info`) that scans `.csproj` TargetFrameworks/PackageReferences and source folders to report only actual `.NET`/`C#` versions, architecture layers, installed packages, and current school year — plus optional CLI overrides (`--architecture`, `--technologies`, `--school-year`).

### Added
- **Regression Test (`scripts/Run-Evals.py`):** Automated test verifying a `Google.GenAI`-only `.NET 10` project renders `C# 14`, `.NET 10`, and `Google Gemini AI (Google.GenAI)` without leaking hardcoded `SQLite`, `Repository`, `xUnit`, or `C# 12`.

### Teacher Upgrade Action
- Run `-Upgrade` / `--upgrade` on student projects and re-generate the PDF to refresh the cover metadata.

---

## [1.5.5] - 2026-12-06

### Added
- **Project-Level First Vertical Slice Gate (`studentCapabilityMode=true` Only):** Added `First Vertical Slice Gate: Pending -> Passed` (with Anti-Bypass concrete layer files in `Verified Slice Reference`) across `SKILL.md`, `references/student-capability-gates.md`, `AGENTS.md`, `CLAUDE.md`, `project-template/AGENTS.md`, `README.md`, `Learning/Student-Mastery.md`, `Learning/Current-Phase.md`, `phase-status-template.md`, `Setup-Skills.ps1/.sh`, and `Record-Learning-Change.ps1/.sh`. Locks routine production code delegation (`Options 2 & 3`) until one complete end-to-end vertical slice (`View <-> ViewModel <-> Service <-> Persistence/Backend`, optionally built across 2–3 incremental sub-slices) passes `VERIFICATION_AUDITOR`, while explicitly keeping unit tests unlocked under `includeTests` / `testManagementMode`.
- **Automatic Gate Unlock & Optional 5-Minute Classroom Walkthrough Rubric:** `VERIFICATION_AUDITOR` automatically unlocks `First Vertical Slice Gate: Passed` upon end-to-end verification and includes a non-blocking pedagogical recommendation for a 5-minute live teacher walkthrough (backed by a 5-criterion rubric in `references/student-capability-gates.md`).
- **3 New Deterministic Evals (`32/32` Total):** Added `slice-1-locks-routine-delegation`, `partial-slice-without-backend-keeps-gate-pending`, and `slice-1-complete-unlocks-gate-and-recommends-teacher-check`.

### Teacher Upgrade Action
- Run `-Upgrade` / `--upgrade` on student projects. For students already past their first working end-to-end slice, add `First Vertical Slice Gate: Passed` and `Verified Slice Reference` to `Learning/Student-Mastery.md` (or let `VERIFICATION_AUDITOR` record it on the next verified slice).

---

## [1.5.4] - 2026-12-06

### Added
- **Auto-Viewport Sizing & Clipping Guard (`Capture-Mockup-Blocks.py`):** Automatically resizes the Playwright viewport before capturing based on `[data-guide-overview]` `scrollWidth` and `scrollHeight` (+ `64px` safety margin), adds optional `--viewport-width` / `--viewport-height` overrides, and runs a strict Clipping Guard (`box.x >= 0` and `box.x + box.width <= viewport.width`) before every `screenshot()` so overflowing RTL or wide diagrams fail fast instead of saving clipped PNGs.
- **Mobile vs. Wide Diagram Layout Guidance (`references/html-mockup-guide.md`):** Explicitly distinguishes between mobile screen mockups (`width: min(390px, 100%)`) and wide workflow/architecture diagrams (`max-width` or `--viewport-width`).
- **Mandatory Visual PNG Inspection (`maui-step-guide-author/SKILL.md`):** Updated `Quality Bar` to explicitly require visual inspection of generated PNG files (at minimum `-overview.png` and wide blocks) before embedding and compiling the PDF.

### Teacher Upgrade Action
- Run `-Upgrade` / `--upgrade` on student projects; no manual edits required.

---

## [1.5.3] - 2026-12-06

### Added
- **A4 Print-Width Table Validation (`Validate-Learning-Book.py`):** Switched Playwright HTML print validation from `1280px` to the exact A4 printable width (`688px`, accounting for `14mm` left/right margins) and added programmatic detection for clipped/overflowing table columns (`table-column-clipped`) and broken/wrapped C# method or column identifiers inside table cells (`table-identifier-wrapped`).
- **Print-Safe Table Auto-Fit (`Generate-Learning-Book-Pdf.py`):** Kept `table code` and identifier-only cells unbroken (`white-space: nowrap; word-break: keep-all;`), allowed multi-word headers to wrap naturally between words, and added `fitTablesForA4Print` to tighten wide tables cleanly to A4 printable width.
- **New Eval & Live Playwright Regression Test:** Added `pdf-table-no-clipped-columns-or-broken-identifiers`.

### Teacher Upgrade Action
- Run `-Upgrade` / `--upgrade` on student projects; no manual edits required.

---

## [1.5.2] - 2026-12-05

### Added
- **Official .NET MAUI 2D Graphics & Canvas References:** Added `Microsoft.Maui.Graphics` overview, `GraphicsView`, and `ICanvas` Draw documentation as Single Source of Truth references across guardrails, Bagrut Section `9.1`/`9.3`, `SKILL.md`, `project-template/AGENTS.md`, and `AI-And-External-Code-Attribution.md`.
- **Clean MVVM Separation & xUnit Testing for Graphics:** Kept `IDrawable` (`Draw(ICanvas, RectF)`) in `Views/` or `Controls/`, game state/coordinates in `ViewModels/`, redrawing via `GraphicsView.Invalidate()`, and geometric math tested offline in `xunit.v3`.

### Fixed
- **DevFlow Isolation from Plain Test TFM (`net10.0` / `net11.0`):** Hardened `Ensure-Maui-DevFlow.py/.ps1/.sh` and `Validate-Maui-ObsoleteApis.ps1/.sh` so `Microsoft.Maui.DevFlow.Agent` is conditioned with `'$(TargetFramework)' != 'net10.0' and '$(TargetFramework)' != 'net11.0'` and `MauiProgram.cs` uses `#if DEBUG && (ANDROID || IOS || MACCATALYST || WINDOWS)`, resolving `CS0234` build errors on the plain test library target.

### Teacher Upgrade Action
- Run `-Upgrade` / `--upgrade` on student projects using both `MAUI DevFlow` and unit tests so `.csproj` and `MauiProgram.cs` receive the multi-TFM guard.

---

## [1.5.1] - 2026-12-05

### Added
- **Official .NET MAUI Map Control & Google Maps Android API Key References:** Added `Microsoft.Maui.Controls.Maps` and the official Hebrew Google Maps Android API Key guide as Single Source of Truth references across guardrails, Bagrut Section `9.4`, `SKILL.md`, `project-template/AGENTS.md`, and `AI-And-External-Code-Attribution.md`.
- **Automated Maps Verification (`Validate-Maui-ObsoleteApis.ps1`):** Automatically verifies `.UseMauiMaps()` in `MauiProgram.cs` and `com.google.android.geo.API_KEY` in `Platforms/Android/AndroidManifest.xml` whenever `Microsoft.Maui.Controls.Maps` is referenced.

### Teacher Upgrade Action
- Run `-Upgrade` / `--upgrade` on student projects; no manual edits required.

---

## [1.5.0] - 2026-12-04

### Added
- **Configurable `xunit.v3` Test Provisioning, Management Modes & Blocking Gate (`includeTests` & `testManagementMode`):** Added `"includeTests": true` and `"testManagementMode": "combined"` (`"combined"` | `"agent"` | `"student"`) to `.agents/MAUI-Agent-Mode.json` and `Set-Maui-Agent-Mode.ps1/.sh`. Added `Ensure-Test-Project.ps1/.sh/.py` (`xunit.v3` `>= 4.0.3`, `Microsoft.Testing.Platform`, plain `net10.0`/`net11.0` library target) and `Validate-Tests.ps1/.sh/.py` blocking gate + `Learning/Test-Documentation.md`.
- **Latest-Stable NuGet Enforcement & Official `Google.GenAI` SDK Reference:** Added `https://googleapis.github.io/dotnet-genai/` (`Google.GenAI` `>= 2.2.0`) with mobile `new Client(apiKey: ...)` guardrails, `Validate-Maui-ObsoleteApis` checks (`vertexai: true`, leaked `AIzaSy...` keys, missing Android `INTERNET` permission), and NuGet.org latest-stable verification in `Validate-Maui-Version.ps1/.sh` (with `-Fix`).
- **Two-Layer DevFlow CLI Provisioning (`-SkipCli`) & Android/Diagram PNG + PDF Blocking Gate:** Added global `.NET MAUI DevFlow CLI` installation, Android 14 smartphone-framed `<ScreenName>-android.png` captures, visual PNG diagram exports (`Screen-Flow.png`, `Architecture-UML.png`), and mandatory PDF validation before `Status: COMPLETE`.
- **`SetProperty(ref ...)` ViewModel Soft-Gate:** Scoped `SetProperty(ref ...)` detection to `ViewModels/` / `*ViewModel.cs` with a non-blocking `[PEDAGOGICAL WARNING]` when `ref` is not yet mastered in `Learning/Student-Mastery.md`.

### Teacher Upgrade Action
- Run `-Upgrade` / `--upgrade` on student projects and verify `.agents/MAUI-Agent-Mode.json` contains `"includeTests"` and `"testManagementMode"` (configured via `Set-Maui-Agent-Mode.ps1/.sh` if customizing defaults).

---

## [1.4.1] - 2026-12-02

### Added
- **.NET 10 / .NET 11 TargetFramework Gating (`Ensure-Maui-DevFlow.py/.ps1/.sh`):** Automatically skips (`[SKIP]`) projects targeting `net9.0` or older so builds never break on unsupported frameworks.
- **Opt-Out Flags (`-SkipDevFlow`, `-SkipCli`, `-Remove`) & Deterministic Classroom Baseline Pin (`0.1.0-preview.14.26531.2`):** Initial installs always pin `0.1.0-preview.14.26531.2`; online NuGet upgrades occur only when `--upgrade` / `-Upgrade` is explicitly passed.
- **Optional Python with Auto-Install Attempt & Native Fallback:** `Ensure-Maui-DevFlow.ps1/.sh` falls back to native PowerShell/Bash if Python 3 is unavailable.

### Fixed
- **Hardened Release Leak Validation (`Validate-Maui-ObsoleteApis.ps1/.sh`):** Rejects negated/widened conditions (`!= 'Debug'`, `#if !DEBUG`, `#else`, `#elif`) and adds a POSIX `awk` fallback in `.sh` when Python is absent.

### Teacher Upgrade Action
- Run `-Upgrade` / `--upgrade` on student projects; no manual edits required.

---

## [1.4.0] - 2026-12-01

### Added
- **Automatic Project DevFlow Provisioning (`Ensure-Maui-DevFlow.py/.ps1/.sh`):** Injects `Microsoft.Maui.DevFlow.Agent` under `Debug` in `.csproj` and `#if DEBUG` in `MauiProgram.cs`, with `[RELEASE LEAK]` enforcement and strict precedence over external `dotnet/maui-labs` skills.
- **Live Stage 7 Verification & Pedagogical Bug Hand-Off:** Uses live `MAUI DevFlow` visual tree inspection and screenshot capture when available, and never auto-fixes UI/binding bugs in `studentCapabilityMode=true`.
- **Ministry of Education 5-Unit Smartphone Rubric (883589) Refinements:** Tracks Thresholds 1–4, `>= 1` AI path in Section 5, Section 6 topics (excluding Android-only `ContentProvider`), Section 7 DB persistence, and `RESULT: DECLARATION_CHECK_OK` honesty in `Validate-Bagrut-Compliance.py`.

### Teacher Upgrade Action
- Run `-Upgrade` / `--upgrade` on student projects (pass `-SkipDevFlow` / `--skip-devflow` if opting out of DevFlow).

---

## [1.3.0] - 2026-11-28

### Added
- **5-Unit Smartphone Programming Rubric (883589) Integration:** Added `references/bagrut-5u-requirements.md`, `Learning/Bagrut-Compliance.md`, and `Validate-Bagrut-Compliance.py/.ps1/.sh`.
- **Separate AI & External Code Attribution (`Learning/AI-And-External-Code-Attribution.md`):** Prohibited inline `// Generated by AI` comments in `.cs`/`.xaml`, centralizing disclosures, student modifications, oral-exam notes, and APA bibliography.
- **Automated Mermaid Architecture Diagrams (`Generate-Architecture-Diagrams.py/.ps1/.sh`):** Generates `Screen-Flow.mmd`, `Architecture-UML.mmd`, `Architecture-Diagram-Prompts.md`, and `Architecture-Preview.html`.

### Teacher Upgrade Action
- Run `-Upgrade` / `--upgrade` on student projects to scaffold `Learning/Bagrut-Compliance.md` and `Learning/AI-And-External-Code-Attribution.md`.

---

## [1.2.0] - 2026-11-25

### Added
- **Vanilla C# MVVM Policy:** Enforced explicit `INotifyPropertyChanged` and `ICommand`/`Command` (disallowing MVVM source generators while allowing `CommunityToolkit.Maui` UI controls and `WeakReferenceMessenger`).
- **Two-Track Student Mastery & Anti-Bypass Enforcement:** Separated `Theory evidence` from student-authored `Applied coding evidence` in `Learning/Student-Mastery.md`, blocked chat-based mode switching and `// TODO (Student)` bypasses, and enforced one baton stage per response.
- **Non-Negotiable SQLite Stack & Cross-Platform Validation Suite:** Standardized on `sqlite-net-pcl` + `SQLiteNetExtensions.Async` and shipped `Validate-Maui-Version`, `Validate-Maui-ObsoleteApis`, `Validate-Maui-XamlResources`, `Audit-DI`, and `scripts/Run-Evals.py`.

### Teacher Upgrade Action
- Initial baseline release; install with `scripts/Install-Skill.ps1` or `scripts/Install-Skill.sh`.
