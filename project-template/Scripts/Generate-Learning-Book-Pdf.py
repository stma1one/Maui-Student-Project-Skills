#!/usr/bin/env python3
"""
generate_book_pdf.py
--------------------
A reusable, project-adaptable script for compiling MAUI Learning Books and UI Guides
into a professional, publication-ready PDF book with full RTL support, embedded high-res
images, syntax highlighting, and clean code formatting without horizontal scrollbars.

Usage:
    python generate_book_pdf.py [--project-root <path>] [--app-name <name>] [--output-pdf <path>]
"""

import os
import sys
import re
import json
import html
import base64
import shutil
import tempfile
import datetime
import argparse
import subprocess
import importlib.util
from pathlib import Path

# Ensure UTF-8 output on Windows consoles
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

def find_chrome_executable() -> str:
    """Finds Playwright Chromium first, then Google Chrome or Microsoft Edge executable across platforms."""
    if importlib.util.find_spec("playwright") is not None:
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                pw_exec = pw.chromium.executable_path
                if pw_exec and os.path.exists(pw_exec):
                    return pw_exec
        except Exception:
            pass

    candidates = [
        # Windows Chrome
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        # Windows Edge
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Edge\Application\msedge.exe"),
        # macOS
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        # Linux
        "/usr/bin/google-chrome",
        "/usr/bin/chromium-browser",
        "/usr/bin/chromium",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    raise FileNotFoundError(
        "Could not find Playwright Chromium, Google Chrome, or Microsoft Edge for PDF rendering. "
        "Run: python -m playwright install chromium"
    )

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


def find_project_root(explicit_root: str = None) -> Path:
    """Finds project root containing .csproj, .sln, or Learning folder."""
    if explicit_root:
        return Path(explicit_root).resolve()

    current = Path.cwd()
    for p in [current, *current.parents]:
        if list(p.glob("*.csproj")) or list(p.glob("*.sln")) or (p / "Learning").exists():
            return p
    return current

def detect_project_info(project_root: Path):
    """Detects MAUI project name, real architecture layers, .NET/C# version, and installed packages."""
    excluded_dirs = {".git", ".vs", ".idea", "bin", "obj", "node_modules", "Scripts", ".agents", ".claude", "Learning"}

    def is_excluded(path: Path) -> bool:
        try:
            parts = path.relative_to(project_root).parts
        except ValueError:
            parts = path.parts
        return any(part in excluded_dirs for part in parts)

    csprojs = [p for p in sorted(project_root.rglob("*.csproj")) if not is_excluded(p)]
    app_projects = [p for p in csprojs if not p.stem.lower().endswith(".tests") and not p.stem.lower().endswith("test")]
    test_projects = [p for p in csprojs if p not in app_projects]

    app_name = app_projects[0].stem if app_projects else project_root.name

    app_csproj_text = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in app_projects)
    test_csproj_text = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in test_projects)
    all_csproj_text = app_csproj_text + "\n" + test_csproj_text

    # 1. Detect .NET & matching C# version from TargetFramework(s)
    net_version = None
    csharp_version = None
    tfm_match = re.search(r"<TargetFrameworks?\b[^>]*>([^<]+)</TargetFrameworks?>", all_csproj_text, re.IGNORECASE)
    if tfm_match:
        tfms_raw = tfm_match.group(1)
        ver_match = re.search(r"\bnet(11|10|9|8)\.0\b", tfms_raw, re.IGNORECASE)
        if ver_match:
            major = ver_match.group(1)
            net_version = f".NET {major}"
            csharp_map = {"11": "C# 15", "10": "C# 14", "9": "C# 13", "8": "C# 12"}
            csharp_version = csharp_map.get(major, "C#")

    # 2. Scan real source files strictly inside app_projects directories (excluding *.Tests so Fake*Service.cs never pollutes architecture detection)
    scan_roots = [p.parent for p in app_projects] if app_projects else [project_root]
    test_roots = [p.parent.resolve() for p in test_projects]

    def is_in_test_project(path: Path) -> bool:
        resolved = path.resolve()
        return any(tr == resolved or tr in resolved.parents for tr in test_roots)

    source_files: list[Path] = []
    seen_sources: set[Path] = set()
    for scan_root in scan_roots:
        for p in scan_root.rglob("*"):
            if p.is_file() and p.suffix.lower() in {".cs", ".xaml"} and not is_excluded(p) and not is_in_test_project(p):
                rp = p.resolve()
                if rp not in seen_sources:
                    seen_sources.add(rp)
                    source_files.append(p)
    has_xaml = any(p.suffix.lower() == ".xaml" for p in source_files)
    has_viewmodels = any(
        "viewmodels" in [part.lower() for part in p.relative_to(project_root).parts[:-1]]
        or p.stem.lower().endswith("viewmodel")
        for p in source_files
    )
    has_services = any(
        "services" in [part.lower() for part in p.relative_to(project_root).parts[:-1]]
        or p.stem.lower().endswith("service")
        for p in source_files
    )
    has_repositories = any(
        "repositories" in [part.lower() for part in p.relative_to(project_root).parts[:-1]]
        or "repository" in p.stem.lower()
        for p in source_files
    )
    has_controls = any(
        "controls" in [part.lower() for part in p.relative_to(project_root).parts[:-1]]
        for p in source_files
    )
    has_graphics = False
    for sf in source_files:
        try:
            txt = sf.read_text(encoding="utf-8", errors="ignore")
            if "GraphicsView" in txt or "IDrawable" in txt:
                has_graphics = True
                break
        except OSError:
            continue

    # 3. Build architecture description strictly from detected layers
    arch_parts: list[str] = []
    if has_viewmodels:
        arch_parts.append("MVVM")
    if has_services:
        arch_parts.append("Service Layer")
    if has_repositories:
        arch_parts.append("Repository Pattern")
    if has_controls or has_graphics:
        arch_parts.append("2D Graphics & Custom Controls" if (has_controls and has_graphics) else ("2D Graphics" if has_graphics else "Custom Controls"))
    architecture = ", ".join(arch_parts) if arch_parts else ".NET MAUI"

    # 4. Build technologies list strictly from detected packages & framework
    tech_parts: list[str] = []
    if csharp_version:
        tech_parts.append(csharp_version)
    else:
        tech_parts.append("C#")
    if net_version:
        tech_parts.append(net_version)
    tech_parts.append(".NET MAUI")
    if has_xaml:
        tech_parts.append("XAML")

    pkg_checks = [
        (r'Include\s*=\s*"sqlite-net-pcl"', "SQLite-net-pcl"),
        (r'Include\s*=\s*"SQLiteNetExtensions(?:\.Async)?"', "SQLiteNetExtensions"),
        (r'Include\s*=\s*"Microsoft\.Extensions\.AI(?:\.[^"]*)?"', "Microsoft.Extensions.AI"),
        (r'Include\s*=\s*"Google\.GenAI"', "Google Gemini AI (Google.GenAI)"),
        (r'Include\s*=\s*"OpenAI"', "OpenAI"),
        (r'Include\s*=\s*"Anthropic"', "Anthropic"),
        (r'Include\s*=\s*"OllamaSharp"', "OllamaSharp"),
        (r'Include\s*=\s*"Microsoft\.Maui\.Controls\.Maps"', "MAUI Maps"),
        (r'Include\s*=\s*"CommunityToolkit\.Maui"', "CommunityToolkit.Maui"),
        (r'Include\s*=\s*"[^"]*Firebase[^"]*"|Include\s*=\s*"Google\.Cloud\.Firestore"', "Firebase"),
    ]
    for pattern, label in pkg_checks:
        if re.search(pattern, app_csproj_text, re.IGNORECASE) and label not in tech_parts:
            tech_parts.append(label)

    if has_graphics:
        tech_parts.append("Microsoft.Maui.Graphics")

    if test_projects:
        if re.search(r'Include\s*=\s*"xunit\.v3"', test_csproj_text, re.IGNORECASE):
            tech_parts.append("xUnit v3")
        elif re.search(r'Include\s*=\s*"xunit"', test_csproj_text, re.IGNORECASE):
            tech_parts.append("xUnit")

    technologies = ", ".join(tech_parts)
    school_year = str(datetime.datetime.now().year)

    return {
        "app_name": app_name,
        "app_label": f"{app_name} (.NET MAUI)",
        "architecture": architecture,
        "technologies": technologies,
        "school_year": school_year,
        "root": project_root,
    }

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


def highlight_code(code, name, attrs):
    from pygments import highlight
    from pygments.lexers import get_lexer_by_name, TextLexer
    from pygments.formatters import HtmlFormatter

    lang = (name or "").strip().lower()
    if lang == "mermaid":
        # Never show raw Mermaid code in the PDF; mark for visual PNG rendering while keeping .md untouched
        b64_src = base64.b64encode(code.strip().encode("utf-8")).decode("ascii")
        return f'<div class="mermaid-render-target" data-mermaid-b64="{b64_src}"></div>\n'
    if not lang:
        lang = "text"
    clean_code, hl_indices, marker_warnings = _extract_highlight_ranges(code)
    for warn in marker_warnings:
        print(f"[WARN] highlight_code ({lang}): {warn}", file=sys.stderr)
    try:
        lexer = get_lexer_by_name(lang, stripall=False)
    except Exception:
        lexer = TextLexer()
    formatter = HtmlFormatter(nowrap=True, style="friendly")
    highlighted = highlight(clean_code, lexer, formatter).rstrip("\n")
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

def transform_callouts(html_text: str) -> str:
    """Converts GitHub-style alerts into attractive callout boxes."""
    patterns = {
        r'<blockquote>\s*<p>\s*\[!TIP\]\s*(.*?)</p>': r'<div class="callout callout-tip"><div class="callout-icon">💡</div><div class="callout-content"><p>\1</p>',
        r'<blockquote>\s*<p>\s*\[!NOTE\]\s*(.*?)</p>': r'<div class="callout callout-note"><div class="callout-icon">ℹ️</div><div class="callout-content"><p>\1</p>',
        r'<blockquote>\s*<p>\s*\[!IMPORTANT\]\s*(.*?)</p>': r'<div class="callout callout-important"><div class="callout-icon">⚠️</div><div class="callout-content"><p>\1</p>',
        r'<blockquote>\s*<p>\s*\[!WARNING\]\s*(.*?)</p>': r'<div class="callout callout-warning"><div class="callout-icon">🚨</div><div class="callout-content"><p>\1</p>',
        r'<blockquote>\s*<p>\s*\[!CAUTION\]\s*(.*?)</p>': r'<div class="callout callout-caution"><div class="callout-icon">🛑</div><div class="callout-content"><p>\1</p>',
    }
    for pat, rep in patterns.items():
        html_text = re.sub(pat, rep, html_text, flags=re.DOTALL)
    html_text = html_text.replace('</blockquote>', '</div></div>')
    return html_text

def embed_images(html_text: str, base_dir: Path, learning_dir: Path, missing_images: list[str]) -> str:
    """Embeds local images as inline base64 to avoid Chrome file sandbox issues."""
    from urllib.parse import unquote

    def replace_img(match):
        src = match.group(1)
        if src.startswith("http://") or src.startswith("https://") or src.startswith("data:"):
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

        found_path = None
        for cand in candidates:
            if cand.exists() and cand.is_file():
                found_path = cand
                break

        if found_path:
            ext = found_path.suffix.lower().replace(".", "")
            if ext == "jpg":
                ext = "jpeg"
            elif ext == "svg":
                ext = "svg+xml"
            try:
                with open(found_path, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode("utf-8")
                return f'<img src="data:image/{ext};base64,{b64}" class="embedded-img" alt="{match.group(2)}"'
            except Exception as e:
                print(f"Warning: Failed embedding image {found_path}: {e}")
        missing_images.append(src)
        return match.group(0)

    return re.sub(r'<img\s+src="([^"]+)"\s+alt="([^"]*)"', replace_img, html_text)


def autolink_bare_urls(html_text: str) -> str:
    """Converts bare http(s):// URLs in prose/tables into clickable <a> links without touching tags, existing <a>, or code blocks."""
    skip_tags = {"a", "code", "pre", "script", "style"}
    depth = {t: 0 for t in skip_tags}
    url_re = re.compile(r'https?://[^\s<>"\'\u0590-\u05FF]+')

    def trim_url(raw_url: str) -> tuple[str, str]:
        url = raw_url
        trailing = ""
        while url and url[-1] in ".,;:!?)]}":
            ch = url[-1]
            if ch == ")" and url.count("(") >= url.count(")"):
                break
            if ch == "]" and url.count("[") >= url.count("]"):
                break
            if ch == "}" and url.count("{") >= url.count("}"):
                break
            trailing = ch + trailing
            url = url[:-1]
        return url, trailing

    parts = re.split(r'(<[^>]+>)', html_text)
    out: list[str] = []
    for part in parts:
        if not part:
            continue
        if part.startswith("<") and part.endswith(">"):
            m_open = re.match(r'^<\s*([a-zA-Z0-9]+)\b[^/>]*>$', part)
            m_close = re.match(r'^<\s*/\s*([a-zA-Z0-9]+)\s*>$', part)
            if m_open:
                tag = m_open.group(1).lower()
                if tag in depth:
                    depth[tag] += 1
            elif m_close:
                tag = m_close.group(1).lower()
                if tag in depth and depth[tag] > 0:
                    depth[tag] -= 1
            out.append(part)
        else:
            if any(v > 0 for v in depth.values()):
                out.append(part)
            else:
                def repl(match: re.Match[str]) -> str:
                    url, trailing = trim_url(match.group(0))
                    if not url or url in {"http://", "https://"}:
                        return match.group(0)
                    safe_href = html.escape(url, quote=True)
                    safe_text = html.escape(url)
                    return f'<a href="{safe_href}" target="_blank" rel="noopener noreferrer">{safe_text}</a>{trailing}'
                out.append(url_re.sub(repl, part))
    return "".join(out)


def _build_offline_mermaid_fallback_html(mmd_code: str) -> str:
    """Clean visual HTML diagram fallback when offline (never outputs raw Mermaid source syntax)."""
    lines = [ln.strip() for ln in mmd_code.splitlines() if ln.strip() and not ln.strip().startswith("%%")]
    header = lines[0] if lines else "Diagram"
    body_lines = lines[1:] if len(lines) > 1 else []
    kind_label = "תרשים ויזואלי"
    if header.lower().startswith("classdiagram"):
        kind_label = "תרשים מחלקות (UML Class Diagram)"
    elif header.lower().startswith("erdiagram"):
        kind_label = "תרשים ישויות וקשרים (ERD)"
    elif header.lower().startswith(("flowchart", "graph")):
        kind_label = "תרשים זרימה (Flow Diagram)"
    elif header.lower().startswith("sequencediagram"):
        kind_label = "תרשים רצף (Sequence Diagram)"

    cards: list[str] = []
    current_title = ""
    current_items: list[str] = []
    for ln in body_lines:
        if ln.endswith("{"):
            if current_title:
                items_html = "".join(f"<li>{html.escape(it)}</li>" for it in current_items) or "<li>(entity)</li>"
                cards.append(f'<div class="mmd-card"><div class="mmd-card-title">{html.escape(current_title)}</div><ul>{items_html}</ul></div>')
            current_title = ln.rstrip("{").replace("class ", "").strip()
            current_items = []
        elif ln == "}":
            if current_title:
                items_html = "".join(f"<li>{html.escape(it)}</li>" for it in current_items) or "<li>(entity)</li>"
                cards.append(f'<div class="mmd-card"><div class="mmd-card-title">{html.escape(current_title)}</div><ul>{items_html}</ul></div>')
                current_title = ""
                current_items = []
        elif current_title:
            current_items.append(ln)
        else:
            cleaned = re.sub(r'(-->|--o|--\*|\.\.>|\|\|--o\{|\|\|--\|\||->>)', ' -> ', ln)
            cards.append(f'<div class="mmd-edge">{html.escape(cleaned)}</div>')

    if current_title:
        items_html = "".join(f"<li>{html.escape(it)}</li>" for it in current_items) or "<li>(entity)</li>"
        cards.append(f'<div class="mmd-card"><div class="mmd-card-title">{html.escape(current_title)}</div><ul>{items_html}</ul></div>')

    body_html = "".join(cards) if cards else '<div class="mmd-edge">Visual Diagram</div>'
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
    body {{ margin: 0; padding: 16px; background: #ffffff; font-family: 'Segoe UI', Tahoma, sans-serif; color: #0f172a; }}
    .wrap {{ border: 2px solid #0284c7; border-radius: 12px; padding: 14px; background: #f8fafc; max-width: 760px; }}
    .hdr {{ font-weight: 800; color: #0369a1; font-size: 14px; margin-bottom: 10px; direction: rtl; text-align: right; }}
    .grid {{ display: flex; flex-wrap: wrap; gap: 10px; }}
    .mmd-card {{ border: 1.5px solid #0284c7; border-radius: 8px; background: #fff; min-width: 180px; overflow: hidden; }}
    .mmd-card-title {{ background: #e0f2fe; color: #0c4a6e; font-weight: 700; padding: 6px 10px; font-size: 12px; border-bottom: 1px solid #bae6fd; }}
    .mmd-card ul {{ margin: 6px 10px; padding-left: 14px; font-family: Consolas, monospace; font-size: 11px; }}
    .mmd-edge {{ background: #e0f2fe; color: #0c4a6e; border: 1px solid #7dd3fc; border-radius: 8px; padding: 6px 12px; font-family: Consolas, monospace; font-size: 12px; font-weight: 600; }}
    </style></head><body><div class="wrap" id="diagram-root"><div class="hdr">{html.escape(kind_label)}</div><div class="grid">{body_html}</div></div></body></html>"""


def render_mermaid_blocks_to_images(html_text: str, learning_dir: Path) -> str:
    """Renders every Mermaid block into an embedded visual PNG image so raw Mermaid source never appears in PDF."""
    target_re = re.compile(r'<div class="mermaid-render-target" data-mermaid-b64="([^"]+)"></div>')
    matches = list(target_re.finditer(html_text))
    if not matches:
        return html_text

    images_dir = learning_dir / "Images"
    images_dir.mkdir(parents=True, exist_ok=True)
    rendered_imgs: list[str] = []

    if importlib.util.find_spec("playwright") is not None:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1000, "height": 900}, device_scale_factor=2)
            for idx, m in enumerate(matches, start=1):
                mmd_code = base64.b64decode(m.group(1)).decode("utf-8", errors="ignore")
                png_bytes: bytes | None = None
                try:
                    render_html = f"""<!doctype html><html><head><meta charset="utf-8">
                    <script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"></script>
                    <style>body {{ margin: 0; padding: 16px; background: #ffffff; }} #out {{ display: inline-block; }}</style>
                    </head><body><div id="out"></div>
                    <script>
                    window.__mmdDone = false;
                    (async () => {{
                      try {{
                        mermaid.initialize({{ startOnLoad: false, theme: 'default', securityLevel: 'loose' }});
                        const code = {json.dumps(mmd_code)};
                        const {{ svg }} = await mermaid.render('mmd_{idx}', code);
                        document.getElementById('out').innerHTML = svg;
                        window.__mmdDone = true;
                      }} catch (e) {{
                        window.__mmdDone = 'error';
                      }}
                    }})();
                    </script></body></html>"""
                    page.set_content(render_html, wait_until="networkidle", timeout=8000)
                    page.wait_for_function("() => window.__mmdDone !== false", timeout=6000)
                    status = page.evaluate("() => window.__mmdDone")
                    if status is True:
                        svg_loc = page.locator("#out svg").first
                        if svg_loc.count() == 1:
                            png_bytes = svg_loc.screenshot()
                except Exception:
                    png_bytes = None

                if not png_bytes:
                    # Offline / fallback visual card rendering via Playwright
                    page.set_content(_build_offline_mermaid_fallback_html(mmd_code), wait_until="load")
                    root_loc = page.locator("#diagram-root")
                    png_bytes = root_loc.screenshot()

                out_file = images_dir / f"mermaid-diagram-{idx}.png"
                out_file.write_bytes(png_bytes)
                b64_png = base64.b64encode(png_bytes).decode("ascii")
                rendered_imgs.append(
                    f'<figure class="diagram-figure"><img src="data:image/png;base64,{b64_png}" '
                    f'class="embedded-img diagram-block uml-diagram" alt="Visual Diagram {idx}" /></figure>'
                )
            browser.close()
    else:
        for idx, m in enumerate(matches, start=1):
            rendered_imgs.append(
                f'<div class="callout callout-note"><div class="callout-icon">📊</div>'
                f'<div class="callout-content"><p>תרשים ויזואלי #{idx} (התקן Playwright להמרת Mermaid לתמונת PNG).</p></div></div>'
            )

    result_parts: list[str] = []
    last_end = 0
    for m, img_html in zip(matches, rendered_imgs):
        result_parts.append(html_text[last_end : m.start()])
        result_parts.append(img_html)
        last_end = m.end()
    result_parts.append(html_text[last_end:])
    return "".join(result_parts)


def rewrite_internal_doc_links(html_text: str, target_ext: str, learning_dir: Path) -> str:
    """Rewrite internal links (.md, Learning/*, sibling .html/.pdf) to valid relative paths inside <MauiProjectDir>/Docs/."""
    from urllib.parse import unquote, urlparse

    guides_dir = learning_dir / "Guides"
    diagrams_dir = learning_dir / "Diagrams"
    mockups_dir = learning_dir / "Mockups"
    known_guides = {p.stem.lower() for p in guides_dir.glob("*.md") if p.name.lower() != "readme.md"} if guides_dir.is_dir() else set()
    known_diagrams = {p.stem.lower() for p in diagrams_dir.glob("*.html")} if diagrams_dir.is_dir() else set()
    known_mockups = {p.stem.lower() for p in mockups_dir.glob("*.html")} if mockups_dir.is_dir() else set()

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
            norm = unquote(urlparse(path_part).path).replace("\\", "/")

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

        rel_target = f"./{bucket}/{stem}.{target_ext}" if bucket else f"./{stem}.{target_ext}"
        return f"{prefix}{rel_target}{frag_suffix}{suffix}"

    return re.sub(r'(<a\b[^>]*\bhref\s*=\s*")([^"]*)(")', replace_href, html_text, flags=re.IGNORECASE)


def generate_html_document(combined_md: str, project_info: dict, learning_dir: Path, missing_images: list[str], link_target_ext: str = "html") -> str:
    from markdown_it import MarkdownIt
    from pygments.formatters import HtmlFormatter

    md = MarkdownIt("commonmark", {"html": True}).enable("table")
    md.renderer.rules["fence"] = lambda tokens, idx, _options, _env: highlight_code(
        tokens[idx].content,
        (tokens[idx].info or "").strip().split()[0] if tokens[idx].info else "",
        "",
    )
    md.renderer.rules["code_block"] = lambda tokens, idx, _options, _env: highlight_code(
        tokens[idx].content,
        "text",
        "",
    )
    html_body = md.render(combined_md)
    html_body = render_mermaid_blocks_to_images(html_body, learning_dir)
    html_body = transform_callouts(html_body)
    html_body = embed_images(html_body, learning_dir, learning_dir, missing_images)
    html_body = autolink_bare_urls(html_body)
    html_body = rewrite_internal_doc_links(html_body, link_target_ext, learning_dir)

    formatter = HtmlFormatter(style="default")
    pygments_css = formatter.get_style_defs('.highlight')

    app_name_raw = str(project_info.get("app_name", "MAUI Application"))
    # Derive cover title from the document's first top-level # H1 (ignoring individual '# שיעור N' / '# Lesson N' headers)
    extracted_h1 = ""
    h1_match = re.search(r"^#\s+(.+)$", combined_md, re.MULTILINE)
    if h1_match:
        cand_h1 = h1_match.group(1).strip()
        if not re.match(r"^(?:שיעור|Lesson)\s+\d+\b", cand_h1, re.IGNORECASE):
            extracted_h1 = cand_h1

    cover_title_raw = str(project_info.get("cover_title") or extracted_h1 or f"{app_name_raw} — MAUI Learning Book")
    cover_subtitle_raw = str(
        project_info.get("cover_subtitle")
        or f"ספר הלמידה, הארכיטקטורה והפיתוח המודרך — {app_name_raw}"
    )

    app_name = html.escape(app_name_raw)
    cover_title = html.escape(cover_title_raw)
    cover_subtitle = html.escape(cover_subtitle_raw)
    app_label = html.escape(str(project_info.get("app_label", f"{app_name_raw} (.NET MAUI)")))
    architecture = html.escape(str(project_info.get("architecture", ".NET MAUI")))
    technologies = html.escape(str(project_info.get("technologies", "C#, .NET MAUI")))
    school_year = html.escape(str(project_info.get("school_year", datetime.datetime.now().year)))
    raw_footer = str(project_info.get("footer_text") or "ספר למידה והנדסה — .NET MAUI K-12")
    footer_css_text = raw_footer.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").strip()

    return f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
  <meta charset="UTF-8">
  <title>ספר הלמידה וההנדסה המלא - {app_name}</title>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Assistant:wght@300;400;600;700;800&family=Fira+Code:wght@400;500;700&display=swap');

    :root {{
      --primary: #0284c7;
      --primary-dark: #0369a1;
      --secondary: #6366f1;
      --accent: #f59e0b;
      --text: #0f172a;
      --text-muted: #475569;
      --bg: #ffffff;
      --bg-alt: #f8fafc;
      --border: #cbd5e1;
      --code-bg: #f8fafc;
      --code-border: #e2e8f0;
    }}

    @page {{
      size: A4;
      margin: 16mm 14mm 18mm 14mm;
      @bottom-left {{
        content: "{footer_css_text}";
        font-family: 'Assistant', sans-serif;
        font-size: 8.5pt;
        color: #64748b;
        direction: rtl;
      }}
      @bottom-right {{
        content: counter(page);
        font-family: 'Assistant', sans-serif;
        font-size: 8.5pt;
        color: #64748b;
        font-weight: bold;
      }}
    }}

    * {{
      box-sizing: border-box;
      margin: 0;
      padding: 0;
    }}

    body {{
      font-family: 'Assistant', 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
      direction: rtl;
      text-align: right;
      color: var(--text);
      background: var(--bg);
      line-height: 1.6;
      font-size: 11pt;
    }}

    /* Cover Page */
    .cover-page {{
      page-break-after: always;
      display: flex;
      flex-direction: column;
      justify-content: center;
      align-items: center;
      min-height: 82vh;
      text-align: center;
      padding: 35px 20px;
      border: 3px solid var(--border);
      border-radius: 18px;
      background: linear-gradient(180deg, #f0f9ff 0%, #ffffff 100%);
      margin-top: 15px;
    }}

    .cover-badge {{
      background: #e0f2fe;
      color: #0369a1;
      font-size: 12pt;
      font-weight: 700;
      padding: 6px 18px;
      border-radius: 20px;
      margin-bottom: 24px;
      display: inline-block;
      letter-spacing: 0.5px;
    }}

    .cover-title {{
      font-size: 34pt;
      font-weight: 800;
      color: #0c4a6e;
      margin-bottom: 12px;
      letter-spacing: -0.5px;
    }}

    .cover-subtitle {{
      font-size: 14pt;
      color: var(--text-muted);
      margin-bottom: 30px;
      max-width: 540px;
      line-height: 1.5;
    }}

    .cover-divider {{
      width: 70px;
      height: 4px;
      background: var(--primary);
      border-radius: 2px;
      margin: 0 auto 30px auto;
    }}

    .cover-meta {{
      background: #ffffff;
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px 24px;
      max-width: 440px;
      text-align: right;
      font-size: 10pt;
      box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);
    }}

    .cover-meta p {{
      margin: 6px 0;
      color: #334155;
    }}

    .cover-meta strong {{
      color: #0f172a;
    }}

    /* Typography & Headings */
    h1 {{
      font-size: 20pt;
      font-weight: 800;
      color: #0369a1;
      margin-top: 28px;
      margin-bottom: 14px;
      padding-bottom: 8px;
      border-bottom: 2px solid #e0f2fe;
      page-break-after: avoid;
      break-after: avoid;
    }}

    /* New chapter starts on new page */
    h1.chapter-title {{
      page-break-before: always;
      break-before: page;
      margin-top: 10px;
      font-size: 22pt;
      color: #0284c7;
      border-bottom: 3px solid var(--primary);
    }}

    h2 {{
      font-size: 14pt;
      font-weight: 700;
      color: #0f172a;
      margin-top: 22px;
      margin-bottom: 10px;
      page-break-after: avoid;
      break-after: avoid;
    }}

    h3 {{
      font-size: 12pt;
      font-weight: 700;
      color: #334155;
      margin-top: 16px;
      margin-bottom: 8px;
      break-after: avoid;
      page-break-after: avoid;
    }}

    h4 {{
      font-size: 11pt;
      font-weight: 700;
      color: #1e293b;
      margin-top: 14px;
      margin-bottom: 6px;
      break-after: avoid;
      page-break-after: avoid;
    }}

    h5, h6 {{
      font-size: 10pt;
      font-weight: 700;
      color: #334155;
      margin-top: 12px;
      margin-bottom: 6px;
      break-after: avoid;
      page-break-after: avoid;
    }}

    p {{
      margin-bottom: 10px;
    }}

    ul, ol {{
      margin-bottom: 12px;
      padding-right: 22px;
    }}

    li {{
      margin-bottom: 5px;
    }}

    /* Inline Code */
    code {{
      font-family: 'Fira Code', Consolas, Monaco, monospace;
      font-variant-ligatures: none;
      direction: ltr;
      unicode-bidi: isolate;
      font-size: 9pt;
      background: #f1f5f9;
      color: #0969da;
      padding: 2px 6px;
      border-radius: 4px;
      border: 1px solid #cbd5e1;
      vertical-align: middle;
      font-weight: 500;
    }}

    /* Code Blocks — Print-Perfect Wrapping Without Scrollbars */
    .code-block {{
      direction: ltr;
      text-align: left;
      margin: 14px 0;
      background: #f8fafc;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      overflow: hidden;
      break-inside: auto;
      page-break-inside: auto;
    }}

    .code-block-short {{
      break-inside: avoid;
      page-break-inside: avoid;
    }}

    .code-header {{
      background: #e2e8f0;
      padding: 4px 12px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      border-bottom: 1px solid #cbd5e1;
      break-after: avoid;
      page-break-after: avoid;
    }}

    .code-lang {{
      font-size: 8pt;
      font-weight: 700;
      color: #475569;
      font-family: 'Fira Code', monospace;
    }}

    .code-hl-legend {{
      font-family: 'Assistant', 'Segoe UI', Tahoma, sans-serif;
      direction: rtl;
      font-size: 8pt;
      font-weight: 700;
      color: #92400e;
      background: #fef08a;
      border: 1px solid #f59e0b;
      border-radius: 4px;
      padding: 1px 7px;
      -webkit-print-color-adjust: exact;
      print-color-adjust: exact;
    }}

    pre.highlight {{
      margin: 0;
      padding: 10px 14px;
      overflow-x: hidden !important; /* Eliminates scrollbar on PDF/Print */
      white-space: pre-wrap !important; /* Soft wraps long lines gracefully */
      word-break: break-word !important;
      overflow-wrap: anywhere !important;
      background: #f8fafc !important;
      color: #1e293b;
      font-family: 'Fira Code', Consolas, monospace;
      font-variant-ligatures: none;
      font-size: 8.5pt; /* Crisp size fitting standard lines */
      line-height: 1.45;
      tab-size: 2;
      orphans: 3;
      widows: 3;
    }}

    pre.highlight code {{
      background: transparent !important;
      border: none;
      padding: 0;
      color: inherit;
      font-size: inherit;
      white-space: pre-wrap !important;
      word-break: break-word !important;
      overflow-wrap: anywhere !important;
      unicode-bidi: normal;
    }}

    .highlight .c, .highlight .c1, .highlight .cm {{
      unicode-bidi: isolate;
    }}

    .hl-added {{
      display: inline-block;
      width: calc(100% + 28px);
      background: #fef9c3;
      border-left: 3.5px solid #d97706;
      margin: 0 -14px;
      padding: 0 14px 0 10.5px;
      font-weight: 600;
      -webkit-print-color-adjust: exact;
      print-color-adjust: exact;
    }}

    /* Custom <pre> blocks (e.g. diff views with <mark> highlights) — Print-Safe Wrapping */
    pre:not(.highlight) {{
      direction: ltr;
      text-align: left;
      margin: 14px 0;
      padding: 10px 14px;
      background: #f8fafc;
      color: #1e293b;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      font-family: 'Fira Code', Consolas, monospace;
      font-variant-ligatures: none;
      font-size: 8.5pt;
      line-height: 1.45;
      white-space: pre-wrap;
      word-break: break-word;
      overflow-wrap: anywhere;
      overflow-x: hidden;
    }}

    mark {{
      background: #fef08a;
      color: #0f172a;
      padding: 1px 3px;
      border-radius: 3px;
      font-weight: 600;
    }}

    /* Tables — Print-Safe, No Clipped Columns, No Mid-Identifier Line Breaks */
    table {{
      width: 100%;
      max-width: 100%;
      border-collapse: collapse;
      margin: 14px 0;
      font-size: 8.5pt;
      table-layout: auto;
      break-inside: auto;
      page-break-inside: auto;
    }}

    thead {{
      display: table-header-group;
    }}

    tr {{
      break-inside: avoid;
      page-break-inside: avoid;
    }}

    th, td {{
      padding: 5px 6px;
      border: 1px solid var(--border);
      text-align: right;
      vertical-align: middle;
      word-break: normal;
      overflow-wrap: normal;
      hyphens: none;
    }}

    th {{
      background: #f1f5f9;
      font-weight: 700;
      color: #0f172a;
      font-size: 8.5pt;
      white-space: normal;
    }}

    tr:nth-child(even) {{
      background: #f8fafc;
    }}

    table code {{
      font-size: 7.5pt;
      padding: 1px 4px;
      direction: ltr;
      unicode-bidi: isolate;
    }}

    table code.code-nowrap,
    th.identifier-cell,
    td.identifier-cell {{
      font-size: 7.5pt;
      padding: 1px 4px;
      white-space: nowrap;
      word-break: keep-all;
      overflow-wrap: normal;
      direction: ltr;
      unicode-bidi: isolate;
    }}

    table code.code-wrap {{
      white-space: normal;
      word-break: normal;
      overflow-wrap: break-word;
    }}

    /* Callouts / Alerts */
    .callout {{
      display: flex;
      align-items: flex-start;
      gap: 12px;
      padding: 12px 16px;
      border-radius: 8px;
      margin: 14px 0;
      border-right: 4px solid;
      background: #f8fafc;
      break-inside: avoid;
    }}

    .callout-icon {{
      font-size: 16pt;
      line-height: 1;
    }}

    .callout-content {{
      flex: 1;
      font-size: 10pt;
    }}

    .callout-content p:last-child {{
      margin-bottom: 0;
    }}

    .callout-tip {{
      border-color: #10b981;
      background: #f0fdf4;
      color: #065f46;
    }}

    .callout-note {{
      border-color: #0284c7;
      background: #f0f9ff;
      color: #0c4a6e;
    }}

    .callout-important {{
      border-color: #f59e0b;
      background: #fffbeb;
      color: #92400e;
    }}

    .callout-warning {{
      border-color: #ef4444;
      background: #fef2f2;
      color: #991b1b;
    }}

    .callout-caution {{
      border-color: #dc2626;
      background: #fef2f2;
      color: #991b1b;
    }}

    /* Clickable Links — Clean LTR Isolation in RTL Prose */
    a {{
      color: var(--primary-dark);
      text-decoration: underline;
      direction: ltr;
      unicode-bidi: isolate;
      word-break: break-word;
      overflow-wrap: anywhere;
    }}

    /* Images & UML / ERD Diagrams — Always Fit on a Single A4 Page (Never Slice Across Pages) */
    .embedded-img,
    .diagram-block,
    .uml-diagram,
    .erd-diagram,
    svg.diagram {{
      max-width: 100%;
      width: auto;
      height: auto;
      max-height: 225mm;
      object-fit: contain;
      display: block;
      margin: 12px auto;
      border-radius: 8px;
      border: 1px solid var(--border);
      box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
      break-inside: avoid;
      page-break-inside: avoid;
    }}

    .uml-class-card,
    .erd-entity-card,
    figure.diagram-figure {{
      break-inside: avoid;
      page-break-inside: avoid;
      max-height: 235mm;
    }}

    hr {{
      border: none;
      border-top: 1px solid var(--border);
      margin: 24px 0;
    }}

    {pygments_css}
  </style>
</head>
<body>

  <!-- Cover Page -->
  <div class="cover-page">
    <div class="cover-badge">תיעוד הנדסי ומדריך למידה מלא</div>
    <div class="cover-title">{cover_title}</div>
    <div class="cover-subtitle">{cover_subtitle}</div>
    <div class="cover-divider"></div>
    <div class="cover-meta">
      <p><strong>פרויקט יישום:</strong> {app_label}</p>
      <p><strong>ארכיטקטורה:</strong> {architecture}</p>
      <p><strong>טכנולוגיות:</strong> {technologies}</p>
      <p><strong>שנת לימודים:</strong> {school_year}</p>
    </div>
  </div>

  <!-- Content Body -->
  <div class="content-container">
    {html_body}
  </div>

  <script>
    (function setupA4TableAutoFit() {{
      const A4_PRINT_WIDTH = 688; // A4 (210mm) - 2 * 14mm margin = 182mm (~688px at 96 DPI)
      const identPattern = /^[A-Za-z_][A-Za-z0-9_.*<>()\\[\\],-]*$/;

      function fitTablesForA4Print() {{
        for (const table of document.querySelectorAll('table')) {{
          table.style.zoom = '';
          table.style.fontSize = '';

          for (const cell of table.querySelectorAll('th, td')) {{
            cell.style.padding = '';
            const raw = (cell.textContent || '').trim();
            if (raw && !/\\s/.test(raw) && identPattern.test(raw) && cell.children.length === 0) {{
              cell.classList.add('identifier-cell');
            }}
          }}
          for (const codeEl of table.querySelectorAll('code')) {{
            codeEl.style.fontSize = '';
            codeEl.style.padding = '';
            const ctxt = (codeEl.textContent || '').trim();
            if (ctxt && !/\\s/.test(ctxt) && ctxt.length <= 32) {{
              codeEl.classList.add('code-nowrap');
              codeEl.classList.remove('code-wrap');
            }} else {{
              codeEl.classList.add('code-wrap');
              codeEl.classList.remove('code-nowrap');
            }}
          }}

          const parentWidth = table.parentElement ? table.parentElement.clientWidth : A4_PRINT_WIDTH;
          const maxWidth = Math.min(parentWidth || A4_PRINT_WIDTH, A4_PRINT_WIDTH);
          let measuredWidth = Math.max(table.scrollWidth, Math.ceil(table.getBoundingClientRect().width));

          if (measuredWidth > maxWidth) {{
            table.style.fontSize = '7.5pt';
            for (const cell of table.querySelectorAll('th, td')) {{
              cell.style.padding = '4px 4px';
            }}
            for (const codeEl of table.querySelectorAll('code')) {{
              codeEl.style.fontSize = '6.8pt';
              codeEl.style.padding = '1px 3px';
            }}
            measuredWidth = Math.max(table.scrollWidth, Math.ceil(table.getBoundingClientRect().width));
          }}

          if (measuredWidth > maxWidth) {{
            const scale = Math.max(0.45, (maxWidth - 6) / measuredWidth);
            table.style.zoom = scale.toFixed(3);
          }}
        }}

        // Ensure UML / ERD diagrams and embedded images fit within a single A4 printable page height (never sliced across pages)
        const A4_MAX_DIAGRAM_HEIGHT = 850; // ~225mm at 96 DPI (leaves room for chapter/section heading)
        for (const diag of document.querySelectorAll('.diagram-block, .uml-diagram, .erd-diagram, .uml-class-card, .erd-entity-card, svg.diagram')) {{
          diag.style.zoom = '';
          const h = Math.ceil(diag.getBoundingClientRect().height);
          if (h > A4_MAX_DIAGRAM_HEIGHT) {{
            const scale = Math.max(0.45, (A4_MAX_DIAGRAM_HEIGHT - 6) / h);
            diag.style.zoom = scale.toFixed(3);
          }}
        }}
      }}

      fitTablesForA4Print();
      if (document.fonts && document.fonts.ready) {{
        document.fonts.ready.then(fitTablesForA4Print);
      }}
      window.addEventListener('load', fitTablesForA4Print);
      window.addEventListener('beforeprint', fitTablesForA4Print);
    }})();
  </script>
</body>
</html>"""

def ensure_dependencies(include_validation: bool) -> None:
    required = {
        "markdown_it": "markdown-it-py",
        "pygments": "Pygments",
    }
    if include_validation:
        required.update({"playwright": "playwright", "fitz": "PyMuPDF"})

    missing = [package for module, package in required.items() if importlib.util.find_spec(module) is None]
    if missing:
        packages = ", ".join(missing)
        raise RuntimeError(
            f"Missing Python dependency or dependencies: {packages}. "
            "Install the packaged requirements with: "
            "python -m pip install -r Scripts/Learning-Book-Requirements.txt"
        )


def fix_relative_pdf_links(pdf_path: Path, docs_dir: Path) -> int:
    """Convert local file:// or LINK_GOTOR .pdf annotations into clickable relative LINK_URI annotations."""
    try:
        import fitz  # PyMuPDF
        from urllib.parse import unquote, urlparse
    except ImportError:
        return 0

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
                    new_link = {
                        "kind": fitz.LINK_URI,
                        "from": link["from"],
                        "uri": rel_str,
                    }
                    page.delete_link(link)
                    page.insert_link(new_link)
                    converted += 1
                    dirty = True
        if dirty:
            doc.saveIncr() if pdf_path.stat().st_size > 0 else doc.save(str(pdf_path))
    except Exception:
        # Fallback: full rewrite to temp file if incremental save is unsupported
        try:
            tmp_rewrite = pdf_path.with_suffix(".links.pdf")
            doc.save(str(tmp_rewrite))
            doc.close()
            shutil.move(str(tmp_rewrite), str(pdf_path))
            return converted
        except Exception:
            return converted
    finally:
        if not doc.is_closed:
            doc.close()
    return converted


def main():
    parser = argparse.ArgumentParser(description="Generate MAUI Learning Book PDF.")
    parser.add_argument("--project-root", help="Path to MAUI repository root", default=None)
    parser.add_argument("--app-name", help="App name override", default=None)
    parser.add_argument("--title", help="Optional cover title override", default=None)
    parser.add_argument("--subtitle", help="Optional cover subtitle override", default=None)
    parser.add_argument("--architecture", help="Optional cover architecture override", default=None)
    parser.add_argument("--technologies", help="Optional cover technologies override", default=None)
    parser.add_argument("--school-year", help="Optional cover school year override", default=None)
    parser.add_argument("--footer-text", help="Optional custom @page footer text (replaces default footer without overlap)", default=None)
    parser.add_argument("--output-pdf", help="Destination PDF path", default=None)
    parser.add_argument("--skip-validation", action="store_true", help="Generate artifacts without running the HTML/PDF quality gate.")
    parser.add_argument("--validation-report", help="JSON validation report destination", default=None)
    args = parser.parse_args()

    try:
        ensure_dependencies(include_validation=not args.skip_validation)
    except RuntimeError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2

    project_root = find_project_root(args.project_root)
    learning_dir = project_root / "Learning"
    if not learning_dir.exists():
        learning_dir.mkdir(parents=True, exist_ok=True)

    project_info = detect_project_info(project_root)
    if args.app_name:
        project_info["app_name"] = args.app_name
        project_info["app_label"] = f"{args.app_name} (.NET MAUI)"
    if args.title:
        project_info["cover_title"] = args.title
    if args.subtitle:
        project_info["cover_subtitle"] = args.subtitle
    if args.architecture:
        project_info["architecture"] = args.architecture
    if args.technologies:
        project_info["technologies"] = args.technologies
    if args.school_year:
        project_info["school_year"] = args.school_year
    if args.footer_text:
        project_info["footer_text"] = args.footer_text

    book_md = learning_dir / "MAUI-Learning-Book.md"
    guides_dir = learning_dir / "Guides"

    print(f"Project root: {project_root}")
    print(f"App name: {project_info['app_name']}")

    # Read core book
    if book_md.exists():
        with open(book_md, "r", encoding="utf-8") as f:
            combined_md = f.read()
    else:
        combined_md = f"# ספר הלמידה – {project_info['app_name']}\n\n"

    # Auto-embed clean visual Architecture & UML PNG diagrams once (never append Architecture-Diagram-Prompts.md)
    images_dir = learning_dir / "Images"
    if images_dir.is_dir():
        diagram_candidates: list[tuple[str, str]] = [
            ("Architecture-Overview.png", "מבט-על על הארכיטקטורה"),
            ("Screen-Flow.png", "תרשים זרימת מסכים (Screen Flow)"),
            ("Architecture-ERD.png", "תרשים קשרי ישויות (ERD)"),
        ]
        for uml_png in sorted(images_dir.glob("Architecture-UML*.png")):
            diagram_candidates.append((uml_png.name, f"תרשים מחלקות ({uml_png.stem})"))

        missing_diagrams = [
            (fname, title)
            for fname, title in diagram_candidates
            if (images_dir / fname).is_file() and fname not in combined_md
        ]
        if missing_diagrams:
            parts = ["\n\n---\n\n# תרשימי ארכיטקטורה ומחלקות (Architecture & UML)\n"]
            for fname, title in missing_diagrams:
                parts.append(f"\n## {title}\n\n![{title}](Images/{fname})\n")
            combined_md += "".join(parts)

    # Auto-discover all guides in Learning/Guides/ (excluding README index)
    if guides_dir.exists():
        guide_files = [p for p in sorted(list(guides_dir.glob("*.md"))) if p.name.lower() != "readme.md"]
        for guide_path in guide_files:
            print(f"Discovered guide: {guide_path.name}")
            with open(guide_path, "r", encoding="utf-8") as f:
                guide_content = f.read()

            guide_title = guide_path.stem
            # Clean title for heading
            clean_title = guide_title.replace("-Guide", "").replace("_", " ")
            combined_md += f"\n\n---\n\n# פרק למידה מעשי – מסך: {clean_title} (פירוק לבלוקים והסבר מלא)\n\n"
            # Strip initial H1 to preserve hierarchy
            guide_body = re.sub(r'^#\s+.*?\n', '', guide_content, count=1)
            combined_md += guide_body

    maui_project_dir = find_maui_project_dir(project_root)
    docs_dir = maui_project_dir / "Docs"
    (docs_dir / "Guides").mkdir(parents=True, exist_ok=True)
    (docs_dir / "Diagrams").mkdir(parents=True, exist_ok=True)
    output_pdf = Path(args.output_pdf) if args.output_pdf else (docs_dir / "MAUI-Learning-Book.pdf")
    output_pdf.parent.mkdir(parents=True, exist_ok=True)
    output_html = docs_dir / "MAUI-Learning-Book.html"

    print(f"Rendering HTML document...")
    missing_images: list[str] = []
    full_html = generate_html_document(combined_md, project_info, learning_dir, missing_images)
    if missing_images:
        print("Error: the learning book references missing local images:", file=sys.stderr)
        for image in sorted(set(missing_images)):
            print(f"- {image}", file=sys.stderr)
        return 3
    with open(output_html, "w", encoding="utf-8") as f:
        f.write(full_html)
    print(f"Wrote HTML to: {output_html}")

    try:
        chrome_bin = find_chrome_executable()
    except FileNotFoundError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    print(f"Using browser executable: {chrome_bin}")
    print(f"Generating PDF via headless print...")

    # Render to a temporary file first so Windows PDF viewer locks (WinError 32) are handled gracefully
    with tempfile.TemporaryDirectory(prefix="maui-book-pdf-") as tmp_pdf_dir:
        pdf_html_path = docs_dir / ".MAUI-Learning-Book.pdf-render.html"
        pdf_html_path.write_text(rewrite_internal_doc_links(full_html, "pdf", learning_dir), encoding="utf-8")
        staged_pdf = Path(tmp_pdf_dir) / output_pdf.name
        cmd = [
            chrome_bin,
            "--headless=new",
            "--disable-gpu",
            "--no-pdf-header-footer",
            f"--print-to-pdf={staged_pdf}",
            str(pdf_html_path)
        ]

        try:
            result = subprocess.run(cmd, capture_output=True, text=True)
        finally:
            if pdf_html_path.exists():
                pdf_html_path.unlink()
        if result.returncode != 0:
            print(f"Error generating PDF: {result.stderr}")
            sys.exit(result.returncode)

        if not staged_pdf.exists():
            print("Error: PDF file was not created.")
            return 1

        converted_links = fix_relative_pdf_links(staged_pdf, output_pdf.parent)
        if converted_links > 0:
            print(f"Normalized {converted_links} cross-PDF link(s) to relative LINK_URI annotations.")

        try:
            shutil.copy2(staged_pdf, output_pdf)
        except PermissionError:
            print(
                f"Error: Cannot overwrite '{output_pdf}' because it is currently open/locked by another program (e.g., PDF viewer). "
                "Close the PDF viewer and re-run Generate-Learning-Book-Pdf.py.",
                file=sys.stderr,
            )
            return 5

    if output_pdf.exists():
        size_kb = output_pdf.stat().st_size / 1024
        print(f"SUCCESS: PDF generated successfully! ({size_kb:.1f} KB)")
        print(f"PDF Location: {output_pdf}")
    else:
        print("Error: PDF file was not created.")
        return 1

    if not args.skip_validation:
        validator_candidates = (
            Path(__file__).with_name("validate_learning_book.py"),
            Path(__file__).with_name("Validate-Learning-Book.py"),
        )
        validator = next((candidate for candidate in validator_candidates if candidate.is_file()), validator_candidates[0])
        report_path = Path(args.validation_report) if args.validation_report else learning_dir / "MAUI-Learning-Book.validation.json"
        if not validator.is_file():
            print(f"Error: validation script was not found: {validator}", file=sys.stderr)
            return 4

        validation = subprocess.run(
            [
                sys.executable,
                str(validator),
                "--html", str(output_html),
                "--pdf", str(output_pdf),
                "--report", str(report_path),
                "--project-root", str(project_root),
            ],
            capture_output=True,
            text=True,
        )
        if validation.stdout:
            print(validation.stdout, end="")
        if validation.stderr:
            print(validation.stderr, end="", file=sys.stderr)
        if validation.returncode != 0:
            return validation.returncode

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
