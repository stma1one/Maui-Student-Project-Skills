# MAUI Step Guide Author

A **100% self-contained, standalone** agent skill that turns any `.NET MAUI` project into Hebrew source-grounded screen guides, `UI Layout Anatomy` diagrams, HTML visual mockups, and validated HTML/PDF learning books.

- **Standalone Mode:** Works directly on any `.NET MAUI` repository without installing `maui-k12-baton-workflow` or creating `MAUI-Agent-Mode.json`.
- **Baton-Integrated Mode:** When installed alongside `maui-k12-baton-workflow` (or when `.agents/MAUI-Agent-Mode.json` exists), automatically respects `studentCapabilityMode=true` and all Baton workflow gates.

It supports three common authoring needs:

1. **A build-along book for a new project**: start from the empty or starter project and grow the book one small milestone at a time.
2. **A roadmap and chapters for an existing project**: inspect the current repository, agree on the learning goal, and break the gap into small source-grounded steps.
3. **A UI-replication guide**: explain a screen block by block, using live `MAUI DevFlow` screenshots when available or clearly labelled HTML visual models as fallback.

## Standalone Installation & Upgrade

```powershell
# Windows (PowerShell)
.\Install-Skill.ps1 -Target Project -ProjectPath C:\Path\To\YourMauiApp
# Non-destructive upgrade (preserves Learning/*.md):
.\Install-Skill.ps1 -Target Project -ProjectPath C:\Path\To\YourMauiApp -Upgrade
```

```bash
# macOS / Linux
./Install-Skill.sh Project /path/to/YourMauiApp
# Non-destructive upgrade (preserves Learning/*.md):
./Install-Skill.sh Project /path/to/YourMauiApp --upgrade
```

## Bundled CLI Tools (`Scripts/` or `scripts/`)

- `Generate-Layout-Anatomy.py` — generates annotated `Learning/Images/<ScreenName>-Layout-Anatomy.png` diagrams from live screenshots + zones JSON (Route A) or HTML mockups via Playwright DOM (Route B) with a collision-free external label rail.
- `Capture-Mockup-Blocks.py` — captures HTML mockup overview + block snapshots into `Learning/Images/`.
- `Export-Docs-Pdfs.py` — exports individual `Learning/Guides/*.md` chapters and `Learning/Diagrams/*.html` diagrams to `<MauiProjectDir>/Docs/{Guides,Diagrams}/*.{pdf,html}`.
- `Generate-Learning-Book-Pdf.py` — compiles the unified Hebrew RTL PDF book (`<MauiProjectDir>/Docs/MAUI-Learning-Book.pdf`) and automatically runs `Validate-Learning-Book.py`.
- `Validate-Learning-Book.py` — validates HTML/PDF layout, links, images, `[NEW-START]`/`[NEW-END]` marker balance, and guide Markdown (`--strict-guides` promotes compatibility warnings to blocking errors).

## Quality Gate

The bundled PDF builder runs `validate_learning_book.py` (`Validate-Learning-Book.py`) by default. A book is not ready to publish if the validation report flags:

- missing or outdated `Docs/MAUI-Learning-Book.pdf` relative to `Learning/MAUI-Learning-Book.md` or `Learning/Guides/*.md`;
- missing or corrupt (`0`-byte / invalid header) guide images;
- unbalanced `[NEW-START]`/`[NEW-END]` stage highlight markers;
- missing screen images in `Learning/Images/` for any project screen (`Views/*.xaml` or `Learning/Guides/*-Guide.md`);
- horizontally clipped or overflowing code/table blocks;
- empty PDF pages, text outside page boundaries, broken links, or unreplaced template placeholders.

## Prerequisites

Install the declared Python packages and browser runtime before rendering snapshots or PDFs:

```powershell
python -m pip install -r .\Scripts\Learning-Book-Requirements.txt
python -m playwright install chromium
```
