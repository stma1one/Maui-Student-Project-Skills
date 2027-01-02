# HTML Visual-Model Guide

Use an HTML mockup when an emulator is unavailable and a visual block diagram will help the student understand a MAUI screen. The mockup documents the intended composition; it does not replace native rendering tests.

Save the file as `Learning/Mockups/<ScreenName>.html`. Mark one overview and each teachable block with stable data attributes so the capture tool can work for any screen.

## Choosing the Right Container Width (Mobile Screen vs. Wide Workflow / Architecture Diagram)

Always distinguish explicitly between the two HTML visual-model layouts:

1. **Mobile Screen Mockup (מוקאפ של מסך מובייל — Default for MAUI Pages):**
   - Set `[data-guide-overview] { width: min(390px, 100%); ... }` so the mockup reflects authentic smartphone proportions.
   - `Capture-Mockup-Blocks.py` automatically captures `<ScreenName>-overview.png`, each `<ScreenName>-block<N>-*.png`, and the Android 14 smartphone-framed `<ScreenName>-android.png`.
2. **Wide Workflow / Architecture Diagram (תרשימי Workflow / ארכיטקטורה רחבים):**
   - For multi-column screen flows, MVVM architecture diagrams, or wide data-flow diagrams that do not belong inside a `390px` phone width, use `width: 100%; max-width: 1000px;` (or another suitable `max-width`) on `[data-guide-overview]`, **or** pass explicit `--viewport-width` (and optionally `--viewport-height`) when invoking `Capture-Mockup-Blocks.py`:
     ```powershell
     python .\Scripts\Capture-Mockup-Blocks.py `
       --mockup .\Learning\Mockups\ArchitectureFlow.html `
       --screen ArchitectureFlow `
       --viewport-width 1100
     ```
   - Before taking any screenshot, `Capture-Mockup-Blocks.py` automatically resizes the viewport from `[data-guide-overview]`'s `scrollWidth` and `scrollHeight` (plus a `64px` safety margin, unless overridden with `--viewport-width` / `--viewport-height`) and runs a **Clipping Guard** verifying `box.x >= 0` and `box.x + box.width <= viewport.width`. If any block overflows horizontally (especially in `dir="rtl"` layouts), the script fails immediately with a clear error instead of saving a clipped PNG.

## Diagram Readability, RTL Arrow Safety & Print CSS Rules

1. **RTL Arrow Safety (CRITICAL):**
   - Inside `dir="rtl"` HTML diagrams, arrow glyphs (`◀━━━`, `━━━▶`, `◀━━▶`) and English transition labels (`AI ← Service`, `Service → UI`) flip backwards unless isolated.
   - Always apply `direction: ltr; unicode-bidi: isolate;` on arrow elements (`.arr`) and wrap English transition labels in `<span dir="ltr">...</span>` so the left word matches the left column and the arrowhead points in the true data direction.
2. **High-Contrast Light Theme Only (Print-Safe):**
   - Never use dark `#0f172a` backgrounds inside diagram code panels or flow cards — use light `#f8fafc` / `#ffffff` backgrounds with dark high-contrast text (`#0f172a` / `#1e293b`) and warm yellow `#fef08a` highlights so diagrams stay crisp in PDF and print.
3. **Standalone Diagram Print CSS (`@media print`):**
   - Any standalone HTML diagram that may be printed directly to A4 PDF should include:
     ```css
     @page { size: A4 portrait; margin: 12mm; }
     @media print {
       body { padding: 0; background: #ffffff; }
       [data-guide-overview] { width: 100%; max-width: 100%; }
     }
     ```

## Mobile Screen Mockup Template (`width: min(390px, 100%)`)

```html
<!doctype html>
<html lang="he" dir="rtl">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Dashboard visual model</title>
  <style>
    * { box-sizing: border-box; }
    body { margin: 0; padding: 24px; background: #f1f5f9; font-family: "Segoe UI", sans-serif; }
    [data-guide-overview] { width: min(390px, 100%); min-height: 760px; margin: auto; overflow: hidden; border-radius: 30px; background: #f8fafc; box-shadow: 0 12px 32px rgba(15, 23, 42, 0.14); border: 1px solid #cbd5e1; }
    [data-guide-block] { position: relative; margin: 12px; padding: 18px; border: 2px dashed #6366f1; border-radius: 18px; background: white; }
    [data-guide-block]::before { content: attr(data-guide-block); position: absolute; top: 6px; inset-inline-end: 8px; color: #4338ca; font-size: 12px; font-weight: 700; }
    .hero { min-height: 190px; padding-top: 52px; color: white; background: linear-gradient(135deg, #4f46e5, #7c3aed); }
  </style>
</head>
<body>
  <main data-guide-overview>
    <section class="hero" data-guide-block="hero">
      <h1>כותרת המסך</h1>
      <p>תיאור קצר של ייעוד המסך ומה מוצג למשתמש.</p>
    </section>
    <section data-guide-block="summary">
      <h2>סיכום נתונים</h2>
      <p>Map this block to the actual MAUI `Border` or layout container.</p>
    </section>
    <section data-guide-block="actions">
      <button type="button">שמירה</button>
    </section>
  </main>
</body>
</html>
```

Capture it with:

```powershell
python .\Scripts\Capture-Mockup-Blocks.py `
  --mockup .\Learning\Mockups\Dashboard.html `
  --screen Dashboard
```

The output is:

```text
Learning/Images/Dashboard-overview.png
Learning/Images/Dashboard-block1-hero.png
Learning/Images/Dashboard-block2-summary.png
Learning/Images/Dashboard-block3-actions.png
Learning/Images/Dashboard-snapshots.json
```

Use a different `--overview-selector` or `--block-selector` only when the supplied attributes cannot be used. The tool exits with an error if the overview selector matches anything other than one element or if no blocks are found.

## 3-Lane Color-Coded Data Flow Diagram Template (`--viewport-width 1120`)

For every core feature (e.g., UI -> ViewModel -> Service -> SQLite / REST API / AI Provider), author `Learning/Mockups/<Feature>-DataFlow.html` using this 3-lane color-coded sequence structure and capture it with `--viewport-width 1120`:

- **Right Lane (Purple):** `UI & Data` (`Page`, `ViewModel`, `ObservableCollection`)
- **Middle Lane (Indigo; Yellow `#fef9c3` for local C# execution/tools/validation):** `Service / Logic`
- **Left Lane (Green):** `External AI / Database / REST API / Engine`
- **Cross-Lane Split Bridge:** 2-color split card with an LTR-isolated directional arrow (`direction: ltr; unicode-bidi: isolate;`) so `AI ← Service` / `Service → UI` never flips in `dir="rtl"`.

```html
<!doctype html>
<html lang="he" dir="rtl">
<head>
  <meta charset="utf-8">
  <title>תרשים זרימת מידע (Data Flow)</title>
  <style>
    @page { size: A4 portrait; margin: 12mm; }
    * { box-sizing: border-box; }
    body { margin: 0; padding: 20px; background: #ffffff; font-family: "Segoe UI", Tahoma, sans-serif; color: #0f172a; }
    [data-guide-overview] { width: 1080px; max-width: 100%; margin: 0 auto; border: 1.5px solid #cbd5e1; border-radius: 16px; overflow: hidden; background: #ffffff; }
    .banner { background: linear-gradient(135deg, #1e1b4b, #3730a3); color: #fff; padding: 16px 24px; }
    .banner h1 { margin: 0 0 4px 0; font-size: 20px; }
    .banner p { margin: 0; font-size: 13px; color: #e0e7ff; }
    .lanes-head, .step-row { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 14px; padding: 10px 18px; }
    .lane-hdr { text-align: center; padding: 10px; border-radius: 10px; font-weight: 800; font-size: 13px; border: 2px solid; }
    .hdr-ui { background: #f5f3ff; border-color: #8b5cf6; color: #4c1d95; }
    .hdr-svc { background: #eef2ff; border-color: #6366f1; color: #312e81; }
    .hdr-ext { background: #ecfdf5; border-color: #10b981; color: #065f46; }
    .box { padding: 10px 12px; border-radius: 10px; border: 1.5px solid; font-size: 12.5px; line-height: 1.45; }
    .box-ui { background: #faf5ff; border-color: #c4b5fd; }
    .box-svc { background: #eef2ff; border-color: #a5b4fc; }
    .box-local { background: #fefce8; border-color: #eab308; }
    .box-ext { background: #ecfdf5; border-color: #6ee7b7; }
    .bridge { grid-column: span 2; display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 10px; border-radius: 10px; border: 1.5px solid #94a3b8; overflow: hidden; background: #f8fafc; }
    .bridge-cell { padding: 10px 12px; font-size: 12.5px; }
    .arr { direction: ltr; unicode-bidi: isolate; text-align: center; font-weight: 800; font-size: 12px; color: #312e81; padding: 4px 8px; }
    .step-num { display: inline-block; width: 20px; height: 20px; line-height: 20px; text-align: center; border-radius: 50%; background: #4f46e5; color: #fff; font-size: 11px; font-weight: 800; margin-inline-end: 6px; }
    .takeaway { margin: 10px 18px 16px 18px; padding: 10px 14px; border: 1.5px dashed #94a3b8; border-radius: 10px; background: #f8fafc; font-size: 12.5px; color: #334155; }
    @media print { body { padding: 0; } [data-guide-overview] { width: 100%; } }
  </style>
</head>
<body>
  <main data-guide-overview>
    <div class="banner">
      <h1>תרשים זרימת מידע • מהמסך אל השירות והספק החיצוני וחזרה</h1>
      <p>סגול = מסך ונתונים | אינדיגו = שירות ולוגיקה (צהוב = הרצה מקומית) | ירוק = מסד נתונים / API חיצוני</p>
    </div>
    <div class="lanes-head" data-guide-block="lanes">
      <div class="lane-hdr hdr-ui">מסך ונתונים (UI &amp; Data)</div>
      <div class="lane-hdr hdr-svc">שירות ולוגיקה (C# Service)</div>
      <div class="lane-hdr hdr-ext">מסד נתונים / שרת חיצוני (DB / API)</div>
    </div>
    <div class="step-row" data-guide-block="step1">
      <div class="box box-ui"><span class="step-num">1</span>קליטת פעולת משתמש ב-<code>ViewModel</code> ועדכון <code>IsLoading</code>.</div>
      <div></div><div></div>
    </div>
    <div class="step-row" data-guide-block="step2">
      <div></div>
      <div class="bridge">
        <div class="bridge-cell box-svc"><span class="step-num">2</span>ה-Service מכין נתונים וקורא לספק.</div>
        <div class="arr"><span dir="ltr">External &#8592; Service</span><br/>&#9664;&#9473;&#9473;&#9473;</div>
        <div class="bridge-cell box-ext">ביצוע שאילתה / קריאת רשת והחזרת תשובה.</div>
      </div>
    </div>
    <div class="step-row" data-guide-block="step3">
      <div class="bridge">
        <div class="bridge-cell box-ui"><span class="step-num">3</span>ה-<code>ViewModel</code> מעדכן את <code>ObservableCollection</code> ומכבה <code>IsLoading</code>.</div>
        <div class="arr"><span dir="ltr">Service &#8594; UI</span><br/>&#9473;&#9473;&#9473;&#9654;</div>
        <div class="bridge-cell box-svc">ה-Service מחזיר תוצאה נקייה ל-ViewModel.</div>
      </div>
      <div></div>
    </div>
    <div class="takeaway"><strong>שימו לב להפרדה:</strong> המסך וה-<code>ViewModel</code> אינם תלויים בפרטי המימוש של מסד הנתונים או ספק ה-API.</div>
  </main>
</body>
</html>
```

## Visual Reference Gallery (Lazy-Loaded Examples)

Seven verified reference diagrams live in `references/examples/` as visual quality benchmarks for Hebrew K12 `.NET MAUI` guides.

> **Lazy Loading Rule (IMPORTANT):** Do **not** read all 7 images upfront. Open **only the single matching reference image** with `read_file` when authoring that specific diagram type.

| File | Diagram Pattern | When to Read (`read_file`) |
| :--- | :--- | :--- |
| `references/examples/ref-01-erd-crowsfoot.png` | Crow's-Foot SVG ERD (`1:N` / `1:1` connectors, `||` & `o<` markers, FK pills, legend) | When authoring or reviewing SQLite / `SQLiteNetExtensions` ERD diagrams |
| `references/examples/ref-02-states-and-anatomy.png` | Multi-state visual breakdown & annotated canvas/screen anatomy | When explaining `GraphicsView` / `IDrawable` states, touch gestures, or multi-state UI |
| `references/examples/ref-03-behavior-and-tuning.png` | Physics/logic vector forces, thresholds, and geometry decomposition | When explaining physics, math, collision rules, or tunable constants before code |
| `references/examples/ref-04-mvvm-lifecycle.png` | MVVM data/command loop between `Page`, `ViewModel`, `Engine`/`Service`, and redraw | When illustrating `INotifyPropertyChanged`, `ICommand`, `CanExecute`, or game/UI loops |
| `references/examples/ref-05-binding-converters-anatomy.png` | XAML Binding & `IValueConverter` anatomy from Model property to styled UI control | When teaching `DataTemplate`, compiled bindings (`x:DataType`), or converters |
| `references/examples/ref-06-sequence-flow.png` | Cross-service real-time / network message sequence flow | When documenting SignalR, REST API, WebSocket, or client-server protocols |
| `references/examples/ref-07-ai-json-mapping.png` | Structured AI JSON response mapped side-by-side to C# DTOs and UI cards | When documenting `Microsoft.Extensions.AI` structured JSON output (`AI-1` / `AI-2`) |

### SVG RTL Text & Arrow Isolation Rules (Critical)

1. Inside `<svg>` embedded in `dir="rtl"` HTML, Chromium mirrors punctuation and collapses spacing for mixed Hebrew/English strings unless isolated. Always set `direction="ltr"` (and `text-anchor="start"` where appropriate) on English, code, and numeric `<text>` elements (for example: `0..N`, `Invalidate()`, `#FACC15`, `X: 36..64`).
2. Keep arrow shafts, connector paths, and leader lines strictly clear of callout box borders (`>= 12px` clearance) so labels never touch stroke edges.
3. Prefer explicit pixel coordinates and `box-sizing: border-box` in custom SVG/HTML diagrams so text wraps predictably across Windows, macOS, and Linux Chromium builds.

### Mandatory Vision Self-Check Before Embedding

After rendering any diagram PNG (whether via `Capture-Mockup-Blocks.py`, `Generate-Architecture-Diagrams.py`, or a custom diagram script), **always open the generated PNG with `read_file`** (Vision inspection) before embedding it in a guide or compiling the PDF. Verify:
- Zero overlapping text or colliding legend lines
- Zero clipped labels or off-canvas edges
- Correct LTR arrow/punctuation direction for code identifiers and cardinalities (`1`, `0..N`, `->`)
- Crisp contrast suitable for A4 print PDF

## Cross-Cutting Architecture Overview Template (Layers + Side Infrastructure)

When documenting a multi-layer stage or milestone, you may also author `Learning/Mockups/<Stage>-Architecture.html` combining horizontal layers (`Views + ViewModels` -> `Services` -> `Provider / Persistence`) with a right/left **Cross-Cutting Infrastructure** sidebar (`Configuration`, `SecureStorage / Essentials`, `Error Handling`, `DI Container`) and a bottom *"למה זה בנוי כך?"* rationale box, captured with `--viewport-width 1120`.

## UI Layout Anatomy Diagrams (Source-Agnostic: Live DevFlow Screenshot or HTML Mockup)

Before presenting staged XAML code for a screen, create a **UI Layout Anatomy (`אנטומיית פריסת המסך`)** figure saved at `Learning/Images/<ScreenName>-Layout-Anatomy.png` (existence is validated automatically by `Validate-Learning-Book.py`) that maps the visible screen directly to its MAUI layout hierarchy (`ContentPage -> Grid / StackLayout -> core controls`).

1. **Source-Agnostic Base Image, State & Privacy:** Use the real **`MAUI DevFlow` runtime screenshot** (`Learning/Images/<ScreenName>-live.png` or `*-android.png`) whenever Route A captured one, using realistic populated sample data (never real student PII, phone numbers, or API tokens; note empty-state behavior separately if relevant). Fall back to the **HTML mockup overview** (`Learning/Images/<ScreenName>-overview.png`) only when no live screenshot is available, clearly labelling it as an HTML teaching model.
2. **Professional Terminology:** Always title the diagram **"אנטומיית פריסת המסך (`UI Layout Anatomy`)"** or **"מיפוי היררכיית הפקדים (`Visual Tree Breakdown`)"** — never informal metaphors such as "צילום רנטגן".
3. **Accurate Bounds Measurement & Scale-Aware External Label Rail:**
   - **Route A (Live DevFlow screenshot):** When `MAUI DevFlow` visual-tree coordinates are available (accounting for status-bar inset and display density scaling), use them as the preferred measurement source rather than guessing percentages by eye.
   - **Route B (HTML mockup):** Measure exact section bounds via Playwright DOM `getBoundingClientRect()` relative to `[data-guide-overview]`.
   - Place row/zone badges (`Row 0`, `Row 1`, `Row 2 (*)`) in a dedicated **external tag rail** beside the device frame scaled proportionally to the frame width (`>= 18%` of device frame width, e.g., `>= 74px` at a standard 390–420px mobile preview width), rather than stamping badges on top of buttons or cards.
   - Visually inspect the rendered `Learning/Images/<ScreenName>-Layout-Anatomy.png` with `read_file` before embedding to confirm zero clipped tags and zero overlap.

### Automated Generation (`Scripts/Generate-Layout-Anatomy.py` / `scripts/generate_layout_anatomy.py`)

Use the bundled generator instead of hand-drawing SVG/HTML overlays for every screen:

```bash
# Route A (Live MAUI DevFlow / Android screenshot + DevFlow visual-tree zones JSON)
python Scripts/Generate-Layout-Anatomy.py \
  --screen MapPage \
  --image Learning/Images/MapPage-live.png \
  --zones Learning/Mockups/MapPage-zones.json \
  --density 2.75 --status-bar-px 72 --source live

# Route B (HTML mockup — auto-measures [data-guide-block] via Playwright DOM)
python Scripts/Generate-Layout-Anatomy.py \
  --screen MapPage \
  --mockup Learning/Mockups/MapPage.html \
  --source mockup
```

Each entry in `--zones` accepts `{"label": "Row 0 — כותרת", "control": "Grid / Label", "y": 0, "height": 56}` (either pixel/DIP `y`/`height` with optional `--density` and `--status-bar-px`, or normalized `top_pct`/`height_pct` percentages `0..100`). The tool renders `Learning/Images/<ScreenName>-Layout-Anatomy.png` with a clear source badge (`צילום חי — MAUI DevFlow` vs `מודל לימודי — HTML`) and an automatic collision-free external label rail.
