#!/usr/bin/env python3
"""
export_docs_pdfs.py
-------------------
Cross-platform (Windows / macOS / Linux) standalone PDF exporter for .NET MAUI learning guides
and HTML visual diagrams.

Converts:
  - Every Markdown guide in `Learning/Guides/*.md` (excluding README.md) -> `<MauiProjectDir>/Docs/Guides/<stem>.pdf` & `.html`
  - Every standalone HTML diagram in `Learning/Diagrams/*.html` -> `<MauiProjectDir>/Docs/Diagrams/<stem>.pdf` & `.html`
  - Optional: `Learning/Mockups/*.html` -> `<MauiProjectDir>/Docs/Mockups/<stem>.pdf` & `.html` when `--include-mockups` is passed

Features:
  - Dynamic project-aware cover page per guide (zero hardcoded app names or personal metadata)
  - Hebrew RTL prose with LTR code isolation and print-safe `<pre class="code-diff">` + `<mark>`
  - Smartphone portrait framing (`phone-shot`) for `*-live.png` and `*-android.png`
  - Table identifier protection (`.code-nowrap` for short single tokens, `.code-wrap` for long expressions)
  - Clickable relative cross-PDF links (`LINK_URI` via PyMuPDF, works in Chrome, Edge, VS Code, macOS Preview)
  - Windows PDF-lock safe rendering via temporary staging file (`PermissionError` handled cleanly)
"""

from __future__ import annotations

import argparse
import base64
import html
import importlib.util
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlparse

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


def find_maui_project_dir(project_root: Path) -> Path:
    """Return the directory containing the main .NET MAUI .csproj (alongside Views/, ViewModels/, etc.)."""
    excluded = {
        "bin", "obj", ".git", ".vs", ".idea", ".agents", ".claude",
        "node_modules", "Scripts", "Learning", "project-template", "companion-skills",
    }
    csprojs = [
        p for p in sorted(project_root.rglob("*.csproj"))
        if not any(part in excluded for part in p.parts)
        and not p.stem.lower().endswith(".tests")
        and not p.stem.lower().endswith("test")
    ]
    for cp in csprojs:
        txt = cp.read_text(encoding="utf-8", errors="ignore")
        if "<UseMaui>true</UseMaui>" in txt or "Microsoft.Maui.Controls" in txt:
            return cp.parent
    if csprojs:
        return csprojs[0].parent
    return project_root


def detect_project_meta(project_root: Path) -> dict[str, str]:
    """Detect app name and installed .NET / MAUI technologies from .csproj files."""
    app_name = project_root.name
    techs: list[str] = [".NET MAUI"]
    tfm_label = ".NET 10 MAUI"

    csprojs = [
        p for p in sorted(project_root.rglob("*.csproj"))
        if not any(part in {"bin", "obj", ".git", ".agents", "project-template", "companion-skills"} for part in p.parts)
        and not p.stem.lower().endswith(".tests")
    ]
    all_xml = ""
    for cp in csprojs:
        txt = cp.read_text(encoding="utf-8", errors="ignore")
        all_xml += "\n" + txt
        if "<UseMaui>true</UseMaui>" in txt or "Microsoft.Maui.Controls" in txt:
            app_name = cp.stem
            if "net11.0" in txt:
                tfm_label = ".NET 11 MAUI"
            elif "net10.0" in txt:
                tfm_label = ".NET 10 MAUI"
            elif "net9.0" in txt:
                tfm_label = ".NET 9 MAUI"

    pkg_labels = [
        ("sqlite-net-pcl", "SQLite"),
        ("SQLiteNetExtensions", "SQLiteNetExtensions"),
        ("Microsoft.Extensions.AI", "Microsoft.Extensions.AI"),
        ("Google.GenAI", "Google.GenAI"),
        ("Microsoft.Maui.Controls.Maps", "MAUI Maps"),
        ("CommunityToolkit.Maui", "CommunityToolkit.Maui"),
    ]
    for pkg, label in pkg_labels:
        if pkg.lower() in all_xml.lower() and label not in techs:
            techs.append(label)

    if any(p.stem.lower().endswith(".tests") for p in project_root.rglob("*.csproj")):
        techs.append("xUnit v3")

    return {
        "app_name": app_name,
        "tfm_label": tfm_label,
        "technologies": " · ".join(techs),
    }


def build_footer_html(footer_text: str) -> str:
    safe = html.escape(footer_text)
    return (
        '<div style="width:100%; font-family:\'Segoe UI\',Tahoma,Arial,sans-serif; font-size:7.5pt; '
        'color:#475569; border-top:0.5pt solid #cbd5e1; padding:3px 12mm 0 12mm; '
        'display:flex; justify-content:space-between; align-items:center; direction:rtl; box-sizing:border-box;">'
        f'<span style="text-align:right;">{safe}</span>'
        '<span dir="ltr" style="font-weight:700; color:#64748b; white-space:nowrap; margin-right:8px;">'
        '<span class="pageNumber"></span> / <span class="totalPages"></span></span>'
        '</div>'
    )


def build_guide_cover_html(stem: str, title: str, meta: dict[str, str], author: str, footer_text: str) -> str:
    clean_title = re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(title))
    app_name = html.escape(meta["app_name"])
    tfm_label = html.escape(meta["tfm_label"])
    techs = html.escape(meta["technologies"])
    stage_badge = html.escape(stem.replace("-", " ").replace("_", " "))
    author_card = (
        f'<div class="cover-meta-card"><div class="cover-meta-label">מחבר / מנחה</div>'
        f'<div class="cover-meta-value">{html.escape(author)}</div></div>'
        if author
        else f'<div class="cover-meta-card"><div class="cover-meta-label">סביבת יעד</div>'
        f'<div class="cover-meta-value" dir="ltr">{tfm_label}</div></div>'
    )
    return f"""
    <section class="guide-cover-page">
      <div class="cover-top">
        <div class="cover-org-pill">{app_name} — מדריך למידה (.NET MAUI)</div>
        <div class="cover-stage-badge" dir="ltr">{stage_badge}</div>
      </div>
      <div class="cover-center">
        <h1 class="cover-title">{clean_title}</h1>
        <p class="cover-subtitle">תיעוד הנדסי ומדריך צעד-אחר-צעד עבור פרויקט {app_name}</p>
        <div class="cover-meta-grid">
          <div class="cover-meta-card">
            <div class="cover-meta-label">פרויקט יישום</div>
            <div class="cover-meta-value" dir="ltr">{app_name} ({tfm_label})</div>
          </div>
          <div class="cover-meta-card">
            <div class="cover-meta-label">טכנולוגיות ליבה</div>
            <div class="cover-meta-value" dir="ltr">{techs}</div>
          </div>
          {author_card}
          <div class="cover-meta-card">
            <div class="cover-meta-label">קובץ מקור</div>
            <div class="cover-meta-value" dir="ltr"><code>Learning/Guides/{html.escape(stem)}.md</code></div>
          </div>
        </div>
      </div>
      <div class="cover-bottom">
        <div class="cover-copyright">{html.escape(footer_text)}</div>
      </div>
    </section>
    """


def transform_callouts(html_text: str) -> str:
    patterns = {
        r"<blockquote>\s*<p>\s*\[!TIP\]\s*(.*?)</p>": r'<div class="callout callout-tip"><div class="callout-icon">💡</div><div class="callout-content"><p>\1</p>',
        r"<blockquote>\s*<p>\s*\[!NOTE\]\s*(.*?)</p>": r'<div class="callout callout-note"><div class="callout-icon">ℹ️</div><div class="callout-content"><p>\1</p>',
        r"<blockquote>\s*<p>\s*\[!IMPORTANT\]\s*(.*?)</p>": r'<div class="callout callout-important"><div class="callout-icon">⚠️</div><div class="callout-content"><p>\1</p>',
        r"<blockquote>\s*<p>\s*\[!WARNING\]\s*(.*?)</p>": r'<div class="callout callout-warning"><div class="callout-icon">🚨</div><div class="callout-content"><p>\1</p>',
        r"<blockquote>\s*<p>\s*\[!CAUTION\]\s*(.*?)</p>": r'<div class="callout callout-caution"><div class="callout-icon">🛑</div><div class="callout-content"><p>\1</p>',
    }
    for pat, rep in patterns.items():
        html_text = re.sub(pat, rep, html_text, flags=re.DOTALL)
    return html_text.replace("</blockquote>", "</div></div>")


def embed_images(html_text: str, base_dir: Path, learning_dir: Path) -> str:
    def replace_img(match: re.Match[str]) -> str:
        src = match.group(1)
        alt = match.group(2)
        if src.startswith(("http://", "https://", "data:")):
            return match.group(0)
        decoded_src = unquote(html.unescape(src)).split("#", 1)[0].split("?", 1)[0]
        clean_src = decoded_src.replace("../", "").replace("./", "")
        candidates = [
            (base_dir / decoded_src).resolve(),
            base_dir / clean_src,
            learning_dir / clean_src,
            learning_dir / "Images" / Path(clean_src).name,
            base_dir / "Images" / Path(clean_src).name,
        ]
        found = next((c for c in candidates if c.is_file()), None)
        if not found:
            return match.group(0)
        ext = found.suffix.lower().lstrip(".")
        if ext == "jpg":
            ext = "jpeg"
        elif ext == "svg":
            ext = "svg+xml"
        b64 = base64.b64encode(found.read_bytes()).decode("utf-8")
        is_phone = found.stem.endswith("-live") or found.stem.endswith("-android")
        cls = "embedded-img phone-shot" if is_phone else "embedded-img"
        caption_html = f'<div class="img-caption">{alt}</div>' if alt else ""
        return f'<div class="img-wrap"><img src="data:image/{ext};base64,{b64}" class="{cls}" alt="{alt}">{caption_html}</div>'

    return re.sub(r'<img\s+src="([^"]+)"\s+alt="([^"]*)"[^>]*>', replace_img, html_text)


def protect_table_identifiers(html_text: str) -> str:
    def style_code(m: re.Match[str]) -> str:
        inner = m.group(1)
        plain = html.unescape(re.sub(r"<[^>]+>", "", inner)).strip()
        if plain and not re.search(r"\s", plain) and len(plain) <= 32:
            return f'<code class="code-nowrap">{inner}</code>'
        return f'<code class="code-wrap">{inner}</code>'

    def process_table(tm: re.Match[str]) -> str:
        return re.sub(r"<code>(.*?)</code>", style_code, tm.group(0), flags=re.DOTALL)

    return re.sub(r"<table>.*?</table>", process_table, html_text, flags=re.DOTALL)


def rewrite_internal_doc_links(
    html_text: str,
    target_ext: str,
    current_bucket: str,
    known_guides: set[str],
    known_diagrams: set[str],
    known_mockups: set[str],
) -> str:
    """Rewrite internal links (.md, Learning/*, sibling .html/.pdf) to valid relative paths inside <MauiProjectDir>/Docs/."""
    def replace_href(match: re.Match[str]) -> str:
        prefix, raw_href, suffix = match.group(1), match.group(2), match.group(3)
        href = raw_href.strip()
        lower_href = href.lower()
        if not href or href.startswith("#") or lower_href.startswith(("http://", "https://", "mailto:", "tel:", "data:", "javascript:")):
            return match.group(0)

        if "#" in href:
            path_part, fragment = href.split("#", 1)
            frag_suffix = f"#{fragment}"
        else:
            path_part, frag_suffix = href, ""

        norm = unquote(path_part).replace("\\", "/")
        if lower_href.startswith("file://"):
            parsed = urlparse(path_part)
            norm = unquote(parsed.path).replace("\\", "/")

        low_norm = norm.lower()
        if not (low_norm.endswith(".md") or low_norm.endswith(".html") or low_norm.endswith(".pdf") or "/learning/" in low_norm or low_norm.startswith("learning/")):
            return match.group(0)

        stem = Path(norm).stem
        if not stem:
            return match.group(0)
        low_stem = stem.lower()

        if "diagrams/" in low_norm or low_stem in known_diagrams:
            bucket = "Diagrams"
        elif "mockups/" in low_norm or low_stem in known_mockups:
            bucket = "Mockups"
        elif low_stem == "maui-learning-book":
            bucket = ""
        elif "guides/" in low_norm or low_stem in known_guides or low_norm.endswith(".md"):
            bucket = "Guides"
        else:
            return match.group(0)

        if current_bucket == "":
            rel_target = f"./{bucket}/{stem}.{target_ext}" if bucket else f"./{stem}.{target_ext}"
        elif current_bucket == bucket:
            rel_target = f"./{stem}.{target_ext}"
        else:
            rel_target = f"../{bucket}/{stem}.{target_ext}" if bucket else f"../{stem}.{target_ext}"

        return f"{prefix}{rel_target}{frag_suffix}{suffix}"

    return re.sub(r'(<a\b[^>]*\bhref\s*=\s*")([^"]*)(")', replace_href, html_text, flags=re.IGNORECASE)


def fix_relative_pdf_links(pdf_path: Path, docs_dir: Path) -> int:
    """Convert local file:// or LINK_GOTOR .pdf annotations into clickable relative LINK_URI annotations."""
    if importlib.util.find_spec("fitz") is None:
        return 0
    import fitz  # PyMuPDF

    converted = 0
    doc = fitz.open(str(pdf_path))
    try:
        dirty = False
        for page in doc:
            for link in list(page.get_links()):
                kind = link.get("kind")
                uri = str(link.get("uri") or "")
                file_ref = str(link.get("file") or "")
                target_path: Path | None = None

                if kind == fitz.LINK_URI and uri.lower().startswith("file://") and uri.lower().split("#")[0].endswith(".pdf"):
                    parsed = urlparse(uri)
                    raw_path = unquote(parsed.path)
                    if os.name == "nt" and len(parsed.netloc) == 2 and parsed.netloc[1] == ":":
                        raw_path = f"{parsed.netloc}{raw_path}"
                    elif os.name == "nt" and raw_path.startswith("/") and len(raw_path) > 2 and raw_path[2] == ":":
                        raw_path = raw_path[1:]
                    target_path = Path(raw_path)
                elif kind in (fitz.LINK_GOTOR, fitz.LINK_LAUNCH) and file_ref.lower().endswith(".pdf"):
                    raw_ref = unquote(file_ref)
                    if os.name == "nt" and raw_ref.startswith("/") and len(raw_ref) > 2 and raw_ref[2] == ":":
                        raw_ref = raw_ref[1:]
                    cand = Path(raw_ref)
                    target_path = cand if cand.is_absolute() else (docs_dir / cand)

                if target_path is not None:
                    try:
                        rel_str = os.path.relpath(target_path.resolve(), docs_dir.resolve()).replace("\\", "/")
                    except ValueError:
                        continue
                    if not rel_str.startswith("."):
                        rel_str = f"./{rel_str}"
                    page.delete_link(link)
                    page.insert_link({"kind": fitz.LINK_URI, "from": link["from"], "uri": rel_str})
                    converted += 1
                    dirty = True
        if dirty:
            tmp_rewrite = pdf_path.with_suffix(".links.pdf")
            doc.save(str(tmp_rewrite))
            doc.close()
            shutil.move(str(tmp_rewrite), str(pdf_path))
    finally:
        if not doc.is_closed:
            doc.close()
    return converted


def build_html_document(title: str, body_html: str, pygments_css: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
  <meta charset="UTF-8">
  <title>{html.escape(title)}</title>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Assistant:wght@300;400;600;700;800&family=Fira+Code:wght@400;500;700&display=swap');
    :root {{ --primary: #0284c7; --text: #0f172a; --text-muted: #475569; --border: #cbd5e1; }}
    @page {{ size: A4; margin: 14mm 12mm 18mm 12mm; }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ font-family: 'Assistant', 'Segoe UI', Tahoma, sans-serif; direction: rtl; text-align: right; color: var(--text); background: #fff; line-height: 1.6; font-size: 10.5pt; }}
    .guide-cover-page {{ min-height: 242mm; max-height: 254mm; display: flex; flex-direction: column; justify-content: space-between; padding: 16mm 12mm 10mm 12mm; border: 2px solid #bae6fd; border-top: 8px solid var(--primary); border-radius: 14px; background: linear-gradient(180deg, #f0f9ff 0%, #ffffff 38%, #f8fafc 100%); page-break-after: always; break-after: page; }}
    .cover-top {{ display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; }}
    .cover-org-pill {{ background: #e0f2fe; color: #0369a1; font-weight: 700; font-size: 9.5pt; padding: 5px 12px; border-radius: 999px; border: 1px solid #7dd3fc; }}
    .cover-stage-badge {{ background: #0284c7; color: #fff; font-weight: 800; font-size: 9.5pt; padding: 5px 14px; border-radius: 999px; }}
    .cover-center {{ margin: auto 0; text-align: center; }}
    .cover-title {{ font-size: 22pt; line-height: 1.35; color: #0c4a6e; font-weight: 800; border: none; margin-bottom: 14px; }}
    .cover-subtitle {{ font-size: 11.5pt; color: #334155; font-weight: 600; max-width: 90%; margin: 0 auto 24px auto; }}
    .cover-meta-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; text-align: right; }}
    .cover-meta-card {{ background: #fff; border: 1px solid #cbd5e1; border-right: 4px solid var(--primary); border-radius: 8px; padding: 10px 12px; }}
    .cover-meta-label {{ font-size: 8.5pt; color: #64748b; font-weight: 700; margin-bottom: 3px; }}
    .cover-meta-value {{ font-size: 9.5pt; color: #0f172a; font-weight: 600; }}
    .cover-bottom {{ border-top: 1px solid #cbd5e1; padding-top: 10px; text-align: center; }}
    .cover-copyright {{ font-size: 8.2pt; color: #475569; font-weight: 600; }}
    h1, h2, h3, h4 {{ color: #0f172a; font-weight: 700; page-break-after: avoid; break-after: avoid; }}
    h1 {{ font-size: 18pt; margin: 18px 0 12px 0; color: #0369a1; border-bottom: 1px solid #e2e8f0; padding-bottom: 4px; }}
    h2 {{ font-size: 14pt; margin: 16px 0 8px 0; color: #0284c7; }}
    h3 {{ font-size: 12pt; margin: 12px 0 6px 0; color: #334155; }}
    p {{ margin-bottom: 10px; }}
    ul, ol {{ margin-bottom: 12px; padding-right: 22px; }}
    li {{ margin-bottom: 4px; }}
    code {{ font-family: 'Fira Code', Consolas, Monaco, monospace; font-variant-ligatures: none; direction: ltr; unicode-bidi: isolate; font-size: 9pt; background: #f1f5f9; color: #0369a1; padding: 2px 5px; border-radius: 4px; border: 1px solid #cbd5e1; }}
    .code-block {{ direction: ltr; text-align: left; margin: 12px 0; background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 8px; overflow: hidden; break-inside: auto; }}
    .code-block-short {{ break-inside: avoid; page-break-inside: avoid; }}
    .code-header {{ background: #e2e8f0; padding: 4px 10px; border-bottom: 1px solid #cbd5e1; display: flex; justify-content: space-between; align-items: center; gap: 8px; break-after: avoid; page-break-after: avoid; }}
    .code-lang {{ font-size: 8pt; font-weight: 700; color: #475569; font-family: 'Fira Code', monospace; }}
    .code-hl-legend {{ font-family: 'Assistant', 'Segoe UI', Tahoma, sans-serif; direction: rtl; font-size: 8pt; font-weight: 700; color: #92400e; background: #fef08a; border: 1px solid #f59e0b; border-radius: 4px; padding: 1px 7px; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
    pre.highlight, pre.code-diff, pre:not(.highlight) {{ margin: 0; padding: 10px 12px; direction: ltr; text-align: left; overflow-x: hidden !important; white-space: pre-wrap !important; word-break: break-word !important; overflow-wrap: anywhere !important; background: #f8fafc !important; color: #1e293b; font-family: 'Fira Code', Consolas, monospace; font-variant-ligatures: none; font-size: 8.5pt; line-height: 1.45; orphans: 3; widows: 3; }}
    pre:not(.highlight) {{ margin: 12px 0; border: 1px solid #cbd5e1; border-radius: 8px; }}
    pre code {{ background: transparent !important; border: none; padding: 0; color: inherit; font-size: inherit; }}
    .highlight .c, .highlight .c1, .highlight .cm {{ unicode-bidi: isolate; }}
    mark {{ background: #fef08a; color: #0f172a; padding: 1px 3px; border-radius: 3px; font-weight: 600; }}
    .hl-added {{ display: inline-block; width: calc(100% + 24px); background: #fef9c3; border-left: 3.5px solid #d97706; margin: 0 -12px; padding: 0 12px 0 8.5px; font-weight: 600; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
    table {{ width: 100%; border-collapse: collapse; margin: 12px 0; font-size: 8.2pt; direction: rtl; table-layout: auto; break-inside: auto; }}
    thead {{ display: table-header-group; }}
    tr {{ page-break-inside: avoid; break-inside: avoid; }}
    th, td {{ border: 1px solid var(--border); padding: 5px 6px; text-align: right; vertical-align: top; }}
    th {{ background: #f1f5f9; font-weight: 700; color: #1e293b; }}
    tr:nth-child(even) {{ background: #f8fafc; }}
    table code.code-nowrap {{ white-space: nowrap; display: inline-block; font-size: 7.6pt; }}
    table code.code-wrap {{ font-size: 7.4pt; white-space: normal; overflow-wrap: break-word; word-break: normal; }}
    .callout {{ display: flex; align-items: flex-start; gap: 12px; padding: 10px 14px; border-radius: 8px; margin: 12px 0; border-right: 4px solid; background: #f8fafc; break-inside: avoid; }}
    .callout-icon {{ font-size: 15pt; line-height: 1; }}
    .callout-content {{ flex: 1; font-size: 9.5pt; }}
    .callout-tip {{ border-color: #10b981; background: #f0fdf4; color: #065f46; }}
    .callout-note {{ border-color: #0284c7; background: #f0f9ff; color: #0c4a6e; }}
    .callout-important {{ border-color: #f59e0b; background: #fffbeb; color: #92400e; }}
    .callout-warning, .callout-caution {{ border-color: #ef4444; background: #fef2f2; color: #991b1b; }}
    .img-wrap {{ text-align: center; margin: 12px auto; page-break-inside: avoid; break-inside: avoid; }}
    .img-caption {{ font-size: 8.5pt; color: var(--text-muted); margin-top: 5px; font-weight: 600; }}
    .embedded-img {{ max-width: 100%; max-height: 185mm; width: auto; height: auto; object-fit: contain; display: block; margin: 0 auto; border-radius: 8px; border: 1px solid var(--border); break-inside: avoid; }}
    .embedded-img.phone-shot {{ max-height: 145mm; max-width: 72mm; border: 2px solid #334155; border-radius: 14px; }}
    a {{ color: #0369a1; text-decoration: underline; direction: ltr; unicode-bidi: isolate; }}
    hr {{ border: none; border-top: 1px solid var(--border); margin: 20px 0; }}
    {pygments_css}
  </style>
</head>
<body>
  <div class="content-container">{body_html}</div>
</body>
</html>"""


_NEW_MARKER_RE = re.compile(r"^\s*(?://|#|<!--)\s*\[NEW-(START|END)\]\s*(?:-->)?\s*$")
_SPAN_TAG_RE = re.compile(r"(<span\b[^>]*>|</span>)")


def _extract_highlight_ranges(code: str) -> tuple[str, set[int], list[str]]:
    """Strip standalone [NEW-START]/[NEW-END] comment lines and return (clean_code, hl_indices, warnings).

    Only properly closed [NEW-START]...[NEW-END] pairs are highlighted so an unclosed marker
    never silently turns the rest of the code block yellow. Leading/trailing empty lines are
    trimmed consistently while preserving exact highlight line indices.
    """
    raw_clean: list[str] = []
    warnings: list[str] = []
    ranges: list[tuple[int, int]] = []
    open_start: int | None = None

    for line_no, raw_line in enumerate(code.splitlines(), start=1):
        m = _NEW_MARKER_RE.match(raw_line)
        if m:
            kind = m.group(1)
            if kind == "START":
                if open_start is not None:
                    warnings.append(f"Nested [NEW-START] at code line {line_no}")
                else:
                    open_start = len(raw_clean)
            else:
                if open_start is None:
                    warnings.append(f"Unmatched [NEW-END] without [NEW-START] at code line {line_no}")
                else:
                    ranges.append((open_start, len(raw_clean)))
                    open_start = None
            continue
        raw_clean.append(raw_line)

    if open_start is not None:
        warnings.append("Unclosed [NEW-START] without matching [NEW-END]")

    first_non_empty = 0
    while first_non_empty < len(raw_clean) and not raw_clean[first_non_empty].strip():
        first_non_empty += 1
    last_non_empty = len(raw_clean)
    while last_non_empty > first_non_empty and not raw_clean[last_non_empty - 1].strip():
        last_non_empty -= 1

    trimmed = raw_clean[first_non_empty:last_non_empty]
    hl_indices: set[int] = set()
    for start_idx, end_idx in ranges:
        for idx in range(max(start_idx, first_non_empty), min(end_idx, last_non_empty)):
            hl_indices.add(idx - first_non_empty)

    return "\n".join(trimmed), hl_indices, warnings


def _split_pygments_lines_balanced(highlighted_html: str) -> list[str]:
    """Split Pygments nowrap HTML into physical lines without breaking multi-line <span> tokens."""
    open_tags: list[str] = []
    balanced_lines: list[str] = []
    for phys_line in highlighted_html.splitlines():
        prefix = "".join(open_tags)
        for tok in _SPAN_TAG_RE.findall(phys_line):
            if tok == "</span>":
                if open_tags:
                    open_tags.pop()
            else:
                open_tags.append(tok)
        suffix = "</span>" * len(open_tags)
        balanced_lines.append(f"{prefix}{phys_line}{suffix}")
    return balanced_lines


_HEBREW_RE = re.compile(r"[\u0590-\u05FF]")
_COMMENT_SPAN_RE = re.compile(r'(<span class="(?:c|c1|cm|ch|cs|cpf)">)(.*?)(</span>)')
_COMMENT_DELIM_RE = re.compile(
    r"^(\s*(?:(?://|#|/\*|\*|&lt;!--)\s*)?)(.*?)(\s*(?:\*/|--&gt;)\s*|\s*)$"
)
_SHORT_CODE_BLOCK_MAX_LINES = 12


def _wrap_hebrew_comments_in_line(line: str) -> str:
    """Wrap Hebrew comment bodies in <bdi dir="rtl"> while keeping comment delimiters outside."""
    if not _HEBREW_RE.search(line):
        return line

    def _repl(match: re.Match[str]) -> str:
        open_tag, body, close_tag = match.group(1), match.group(2), match.group(3)
        if not _HEBREW_RE.search(body) or "<bdi" in body:
            return match.group(0)
        dm = _COMMENT_DELIM_RE.match(body)
        if dm and dm.group(2).strip():
            prefix, inner, suffix = dm.group(1), dm.group(2), dm.group(3)
            return f'{open_tag}{prefix}<bdi dir="rtl">{inner}</bdi>{suffix}{close_tag}'
        return f'{open_tag}<bdi dir="rtl">{body}</bdi>{close_tag}'

    return _COMMENT_SPAN_RE.sub(_repl, line)


def highlight_code(code: str, name: str, _attrs: str = "") -> str:
    from pygments import highlight
    from pygments.formatters import HtmlFormatter
    from pygments.lexers import TextLexer, get_lexer_by_name

    lang = (name or "text").strip().lower() or "text"
    clean_code, hl_indices, marker_warnings = _extract_highlight_ranges(code)
    for warn in marker_warnings:
        print(f"[WARN] highlight_code ({lang}): {warn}", file=sys.stderr)
    try:
        lexer = get_lexer_by_name(lang, stripall=False)
    except Exception:
        lexer = TextLexer()
    highlighted = highlight(clean_code, lexer, HtmlFormatter(nowrap=True, style="friendly")).rstrip("\n")
    balanced_lines = [
        _wrap_hebrew_comments_in_line(line)
        for line in _split_pygments_lines_balanced(highlighted)
    ]
    if hl_indices:
        out_lines = [
            f'<span class="hl-added">{line or " "}</span>' if idx in hl_indices else line
            for idx, line in enumerate(balanced_lines)
        ]
        highlighted = "\n".join(out_lines)
    else:
        highlighted = "\n".join(balanced_lines)
    legend = '<span class="code-hl-legend">ממורקר = הקוד החדש בשלב זה</span>' if hl_indices else ""
    safe_lang = html.escape(lang.upper())
    block_cls = "code-block code-block-short" if len(balanced_lines) <= _SHORT_CODE_BLOCK_MAX_LINES else "code-block"
    return f'<div class="{block_cls}" dir="ltr"><div class="code-header"><span class="code-lang">{safe_lang}</span>{legend}</div><pre class="highlight"><code>{highlighted}</code></pre></div>\n'


def main() -> int:
    parser = argparse.ArgumentParser(description="Export individual MAUI Learning Guides and HTML diagrams to standalone PDF & HTML files under <MauiProjectDir>/Docs/.")
    parser.add_argument("--project-root", default=None, help="Path to MAUI solution/repo root (default: parent of Scripts/).")
    parser.add_argument("--output-dir", default=None, help="Destination Docs directory (default: <MauiProjectDir>/Docs).")
    parser.add_argument("--footer-text", default=None, help="Optional custom footer text.")
    parser.add_argument("--author", default="", help="Optional author/mentor name for guide cover pages.")
    parser.add_argument("--skip-covers", action="store_true", help="Omit cover pages on individual guide PDFs.")
    parser.add_argument("--include-mockups", action="store_true", help="Also export Learning/Mockups/*.html to standalone PDF & HTML files under Docs/Mockups/.")
    args = parser.parse_args()

    missing = [pkg for mod, pkg in (("markdown_it", "markdown-it-py"), ("pygments", "Pygments"), ("playwright", "Playwright")) if importlib.util.find_spec(mod) is None]
    if missing:
        print(f"Error: Missing Python dependencies: {', '.join(missing)}. Run: python -m pip install -r Scripts/Learning-Book-Requirements.txt", file=sys.stderr)
        return 2

    from markdown_it import MarkdownIt
    from pygments.formatters import HtmlFormatter
    from playwright.sync_api import sync_playwright

    project_root = Path(args.project_root).resolve() if args.project_root else Path(__file__).resolve().parent.parent
    learning_dir = project_root / "Learning"
    maui_project_dir = find_maui_project_dir(project_root)
    docs_dir = Path(args.output_dir).resolve() if args.output_dir else (maui_project_dir / "Docs")
    docs_guides_dir = docs_dir / "Guides"
    docs_diagrams_dir = docs_dir / "Diagrams"
    docs_guides_dir.mkdir(parents=True, exist_ok=True)
    docs_diagrams_dir.mkdir(parents=True, exist_ok=True)

    meta = detect_project_meta(project_root)
    footer_text = args.footer_text or f"ספר למידה והנדסה — {meta['app_name']} (.NET MAUI)"
    footer_html = build_footer_html(footer_text)
    pygments_css = HtmlFormatter(style="friendly").get_style_defs(".highlight")

    def render_fence(tokens, idx, _options, _env) -> str:
        token = tokens[idx]
        lang = (token.info or "").strip().split()[0] if token.info else ""
        return highlight_code(token.content, lang, "")

    def render_code_block(tokens, idx, _options, _env) -> str:
        return highlight_code(tokens[idx].content, "text", "")

    guides_dir = learning_dir / "Guides"
    md_files = [p for p in sorted(guides_dir.glob("*.md")) if p.name.lower() != "readme.md"] if guides_dir.is_dir() else []
    known_guides = {p.stem.lower() for p in md_files}
    known_diagrams = {p.stem.lower() for p in (learning_dir / "Diagrams").glob("*.html")} if (learning_dir / "Diagrams").is_dir() else set()
    known_mockups = {p.stem.lower() for p in (learning_dir / "Mockups").glob("*.html")} if (learning_dir / "Mockups").is_dir() else set()
    html_jobs: list[tuple[Path, Path]] = []
    if (learning_dir / "Diagrams").is_dir():
        for p in sorted((learning_dir / "Diagrams").glob("*.html")):
            html_jobs.append((p, docs_diagrams_dir))
    if args.include_mockups and (learning_dir / "Mockups").is_dir():
        docs_mockups_dir = docs_dir / "Mockups"
        docs_mockups_dir.mkdir(parents=True, exist_ok=True)
        for p in sorted((learning_dir / "Mockups").glob("*.html")):
            html_jobs.append((p, docs_mockups_dir))

    if not md_files and not html_jobs:
        print(f"[INFO] No Markdown guides or HTML diagrams found under {learning_dir}.")
        return 0

    exported = 0
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        md_parser = MarkdownIt("commonmark", {"html": True}).enable("table")
        md_parser.renderer.rules["fence"] = render_fence
        md_parser.renderer.rules["code_block"] = render_code_block

        with tempfile.TemporaryDirectory(prefix="maui-export-pdfs-") as tmp_str:
            tmp_dir = Path(tmp_str)

            for md_file in md_files:
                raw_md = md_file.read_text(encoding="utf-8", errors="ignore")
                # Strip raw Mermaid code fences before rendering so raw Mermaid never leaks into PDF
                cleaned_md = re.sub(r"```mermaid\b.*?```", "", raw_md, flags=re.DOTALL | re.IGNORECASE)
                title_match = re.search(r"^#\s+(.+)$", cleaned_md, re.MULTILINE)
                title = title_match.group(1).strip() if title_match else md_file.stem
                include_cover = not args.skip_covers
                body_md = re.sub(r"^#\s+.*?\n", "", cleaned_md, count=1) if include_cover else cleaned_md

                body_html = md_parser.render(body_md)
                body_html = transform_callouts(body_html)
                body_html = embed_images(body_html, md_file.parent, learning_dir)
                body_html = protect_table_identifiers(body_html)
                if include_cover:
                    body_html = build_guide_cover_html(md_file.stem, title, meta, args.author, footer_text) + "\n" + body_html

                rendered_html_for_browser = build_html_document(
                    title,
                    rewrite_internal_doc_links(body_html, "html", "Guides", known_guides, known_diagrams, known_mockups),
                    pygments_css,
                )
                target_html = docs_guides_dir / f"{md_file.stem}.html"
                target_html.write_text(rendered_html_for_browser, encoding="utf-8")

                rendered_html_for_pdf = build_html_document(
                    title,
                    rewrite_internal_doc_links(body_html, "pdf", "Guides", known_guides, known_diagrams, known_mockups),
                    pygments_css,
                )
                temp_pdf_html = docs_guides_dir / f".{md_file.stem}.pdf-render.html"
                temp_pdf_html.write_text(rendered_html_for_pdf, encoding="utf-8")
                staged_pdf = tmp_dir / f"{md_file.stem}.pdf"
                target_pdf = docs_guides_dir / f"{md_file.stem}.pdf"

                try:
                    page.goto(temp_pdf_html.resolve().as_uri(), wait_until="networkidle")
                    page.pdf(
                        path=str(staged_pdf),
                        format="A4",
                        print_background=True,
                        display_header_footer=True,
                        header_template="<div></div>",
                        footer_template=footer_html,
                        margin={"top": "14mm", "bottom": "18mm", "left": "12mm", "right": "12mm"},
                    )
                finally:
                    if temp_pdf_html.exists():
                        temp_pdf_html.unlink()
                rel_count = fix_relative_pdf_links(staged_pdf, docs_guides_dir)
                try:
                    shutil.copy2(staged_pdf, target_pdf)
                    rel_note = f", {rel_count} relative PDF links" if rel_count else ""
                    print(f"  [MD -> PDF+HTML] Guides/{target_pdf.name} ({target_pdf.stat().st_size / 1024:.1f} KB{rel_note}) & Guides/{target_html.name}")
                    exported += 1
                except PermissionError:
                    print(f"  [LOCKED] Cannot overwrite '{target_pdf}' (open in PDF viewer). Close viewer and re-run.", file=sys.stderr)

            for html_file, dest_dir in html_jobs:
                target_html = dest_dir / html_file.name
                shutil.copy2(html_file, target_html)
                staged_pdf = tmp_dir / f"{html_file.stem}.pdf"
                target_pdf = dest_dir / f"{html_file.stem}.pdf"
                page.goto(target_html.resolve().as_uri(), wait_until="networkidle")
                page.pdf(
                    path=str(staged_pdf),
                    format="A4",
                    landscape=True,
                    print_background=True,
                    display_header_footer=True,
                    header_template="<div></div>",
                    footer_template=footer_html,
                    margin={"top": "10mm", "bottom": "14mm", "left": "10mm", "right": "10mm"},
                )
                try:
                    shutil.copy2(staged_pdf, target_pdf)
                    print(f"  [HTML -> PDF+HTML] {dest_dir.name}/{target_pdf.name} ({target_pdf.stat().st_size / 1024:.1f} KB) & {dest_dir.name}/{target_html.name}")
                    exported += 1
                except PermissionError:
                    print(f"  [LOCKED] Cannot overwrite '{target_pdf}' (open in PDF viewer). Close viewer and re-run.", file=sys.stderr)

        browser.close()

    print(f"[OK] Exported {exported} standalone guide/diagram PDF+HTML bundle(s) into {docs_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
