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
