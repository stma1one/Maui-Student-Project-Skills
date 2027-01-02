#!/usr/bin/env python3
"""Validate the HTML and PDF learning-book outputs before publication."""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


DEFAULT_PLACEHOLDERS = (
    "<ScreenName>",
    "<AppNamespace>",
    "<Feature or Screen>",
    "<student-facing title>",
    "<observable result>",
    "<actual files, project names, and existing behavior>",
    "<connection to the agreed end goal>",
    "<fact>",
    "<small outcome>",
    "<concept>",
    "<hero/list/action/state>",
    "<actual path>",
    "<actual file path>",
    "<why it belongs here>",
    "<snapshot, test, or manual behavior>",
    "<small, meaningful name>",
    "<One student-facing sentence.>",
    "<View, ViewModel, Model, or Service rationale>",
    "<name>",
    "<One prediction, explanation, or small student-owned extension.>",
    "<Focused expected behavior, test, build, or validation command.>",
    "<next small change>",
    "<Repeat the same contract only for material blocks.>",
    "<a real trade-off in this project>",
    "<why this layer/layout/command owns the behavior>",
    "<a safe extension with a verification criterion>",
    "<official documentation used for a high-friction API or code/control>",
    "TODO: replace",
    "MAUI-Agent-Mode.json",
    "maui-k12-baton-workflow",
    "maui-step-guide-author",
    "@startuml",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate MAUI learning-book HTML and PDF artifacts.")
    parser.add_argument("--html", required=True, help="Generated MAUI-Learning-Book.html")
    parser.add_argument("--pdf", required=True, help="Generated MAUI-Learning-Book.pdf")
    parser.add_argument("--report", required=True, help="JSON validation report destination")
    parser.add_argument("--project-root", default="", help="Optional project root for screen-image and PDF freshness checks")
    parser.add_argument("--placeholder", action="append", default=[], help="Additional token that must not appear in final output")
    parser.add_argument("--offline", "--skip-link-check", dest="offline", action="store_true", help="Skip live HTTP reachability checks for external links (syntax and clickable <a> checks still run)")
    parser.add_argument("--strict-guides", action="store_true", help="Promote guide Markdown warnings (such as bare fences missing a language tag) to blocking errors")
    return parser.parse_args()


def validate_screens_and_pdf_freshness(project_root: Path, pdf_path: Path) -> list[dict[str, object]]:
    issues: list[dict[str, object]] = []
    if not project_root.is_dir():
        return issues

    learning_dir = project_root / "Learning"
    images_dir = learning_dir / "Images"
    guides_dir = learning_dir / "Guides"

    # 1. Check PDF freshness against Markdown sources
    if pdf_path.is_file() and pdf_path.stat().st_size > 0:
        pdf_mtime = pdf_path.stat().st_mtime
        md_sources: list[Path] = []
        book_md = learning_dir / "MAUI-Learning-Book.md"
        if book_md.is_file():
            md_sources.append(book_md)
        if guides_dir.is_dir():
            md_sources.extend(sorted(guides_dir.glob("*.md")))
        for md_file in md_sources:
            if md_file.stat().st_mtime > pdf_mtime + 2.0:
                rel_md = md_file.relative_to(project_root).as_posix()
                issues.append(
                    {
                        "kind": "stale-pdf",
                        "message": f"<MauiProjectDir>/Docs/MAUI-Learning-Book.pdf is older than '{rel_md}'; re-run Generate-Learning-Book-Pdf.py.",
                    }
                )

    # 2. Discover project screens from Views/*.xaml, *Page.xaml, and Learning/Guides/*-Guide.md
    excluded_parts = {".git", ".vs", "bin", "obj", "Scripts", ".agents", "Resources", "Platforms"}
    screens: dict[str, set[str]] = {}

    if guides_dir.is_dir():
        for guide in sorted(guides_dir.glob("*-Guide.md")):
            screen_key = guide.stem[: -len("-Guide")].strip()
            if screen_key and screen_key != "<ScreenName>":
                base_stem = re.sub(r"(Page|View)$", "", screen_key, flags=re.IGNORECASE) or screen_key
                screens.setdefault(screen_key, {screen_key.lower(), base_stem.lower()})

    for xaml in sorted(project_root.rglob("*.xaml")):
        try:
            rel_parts = xaml.relative_to(project_root).parts
        except ValueError:
            continue
        if any(p in excluded_parts for p in rel_parts):
            continue
        if xaml.name.lower() in {"app.xaml", "appshell.xaml", "styles.xaml", "colors.xaml"}:
            continue
        in_views = any(p.lower() == "views" for p in rel_parts[:-1])
        is_page = xaml.stem.lower().endswith("page")
        if in_views or is_page:
            screen_key = xaml.stem
            base_stem = re.sub(r"(Page|View)$", "", screen_key, flags=re.IGNORECASE) or screen_key
            # Avoid duplicate entries if e.g. both Habit and HabitPage exist
            matched_existing = None
            for existing_key, tokens in screens.items():
                if screen_key.lower() in tokens or base_stem.lower() in tokens:
                    matched_existing = existing_key
                    break
            if matched_existing:
                screens[matched_existing].update({screen_key.lower(), base_stem.lower()})
            else:
                screens[screen_key] = {screen_key.lower(), base_stem.lower()}

    image_exts = {".png", ".jpg", ".jpeg", ".webp", ".svg"}
    image_files: list[Path] = []
    if images_dir.is_dir():
        image_files = [p for p in sorted(images_dir.rglob("*")) if p.is_file() and p.suffix.lower() in image_exts and p.stat().st_size > 0]

    if screens:
        if not image_files:
            screen_list = ", ".join(sorted(screens.keys()))
            issues.append(
                {
                    "kind": "missing-images",
                    "message": f"No images found in Learning/Images/ for project screens ({screen_list}). Capture via MAUI DevFlow or HTML mockup + Capture-Mockup-Blocks.py.",
                }
            )
        else:
            for screen_key, candidate_tokens in screens.items():
                matched_imgs: list[Path] = []
                for img in image_files:
                    img_stem_low = img.stem.lower()
                    parent_low = img.parent.name.lower()
                    if any(
                        img_stem_low == tok
                        or img_stem_low.startswith(tok + "-")
                        or img_stem_low.startswith(tok + "_")
                        or tok in img_stem_low
                        or parent_low == tok
                        for tok in candidate_tokens
                    ):
                        matched_imgs.append(img)
                if not matched_imgs:
                    issues.append(
                        {
                            "kind": "missing-screen-image",
                            "message": f"No image found in Learning/Images/ for screen '{screen_key}' (capture live via MAUI DevFlow or fallback HTML mockup + Capture-Mockup-Blocks.py).",
                        }
                    )
                else:
                    # Verify that the screen does not ONLY have Windows desktop screenshots without an Android/mobile screenshot
                    non_windows_imgs = [
                        img for img in matched_imgs if "windows" not in img.stem.lower() and "desktop" not in img.stem.lower()
                    ]
                    if not non_windows_imgs:
                        issues.append(
                            {
                                "kind": "missing-android-screenshot",
                                "message": f"Screen '{screen_key}' only has Windows/desktop screenshot(s) in Learning/Images/. Bagrut 883589 requires Android smartphone visual evidence ('{screen_key}-android.png' via Android emulator/ADB/DevFlow or Capture-Mockup-Blocks.py).",
                            }
                        )

    # 3. Verify that if Architecture/UML Mermaid files exist in Learning/Diagrams/, visual PNG images also exist in Learning/Images/
    diagrams_dir = learning_dir / "Diagrams"
    if diagrams_dir.is_dir():
        if (diagrams_dir / "Screen-Flow.mmd").is_file() and not (images_dir / "Screen-Flow.png").is_file():
            issues.append(
                {
                    "kind": "missing-diagram-image",
                    "message": "Learning/Diagrams/Screen-Flow.mmd exists, but visual PNG 'Learning/Images/Screen-Flow.png' is missing. Run python Scripts/Generate-Architecture-Diagrams.py.",
                }
            )
        if (diagrams_dir / "Architecture-UML.mmd").is_file() and not (images_dir / "Architecture-UML.png").is_file():
            issues.append(
                {
                    "kind": "missing-diagram-image",
                    "message": "Learning/Diagrams/Architecture-UML.mmd exists, but visual PNG 'Learning/Images/Architecture-UML.png' is missing. Run python Scripts/Generate-Architecture-Diagrams.py.",
                }
            )
        if (diagrams_dir / "Architecture-ERD.mmd").is_file() and not (images_dir / "Architecture-ERD.png").is_file():
            issues.append(
                {
                    "kind": "missing-diagram-image",
                    "message": "Learning/Diagrams/Architecture-ERD.mmd exists, but visual PNG 'Learning/Images/Architecture-ERD.png' is missing. Run python Scripts/Generate-Architecture-Diagrams.py.",
                }
            )

    return issues


def validate_html(html_path: Path) -> list[dict[str, object]]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as error:
        raise RuntimeError("Playwright is required. Run: python -m pip install -r Scripts/Learning-Book-Requirements.txt; python -m playwright install chromium") from error

    if not html_path.is_file():
        return [{"kind": "missing-html", "message": f"Generated HTML was not found: {html_path}"}]

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        # Validate at exact A4 printable width (210mm - 2 * 14mm margins = 182mm ~= 688px at 96 DPI)
        page = browser.new_page(viewport={"width": 688, "height": 1000}, device_scale_factor=1)
        page.goto(html_path.resolve().as_uri(), wait_until="networkidle")
        page.emulate_media(media="print")
        page.evaluate("() => (document.fonts && document.fonts.ready) ? document.fonts.ready : Promise.resolve()")
        page.evaluate("() => { window.dispatchEvent(new Event('beforeprint')); }")
        issues = page.evaluate(
            """() => {
                const issues = [];
                const viewportWidth = document.documentElement.clientWidth || 688;

                function countVisualLines(rectList) {
                    const lineTops = [];
                    for (const r of rectList) {
                        if (r.width < 0.5 || r.height < 0.5) continue;
                        if (!lineTops.some(top => Math.abs(top - r.top) <= 2.5)) {
                            lineTops.push(r.top);
                        }
                    }
                    return lineTops.length;
                }

                for (const image of document.querySelectorAll('img')) {
                    if (!image.complete || image.naturalWidth === 0 || image.naturalHeight === 0) {
                        issues.push({ kind: 'image-not-rendered', message: image.getAttribute('src') || '(missing src)' });
                    } else {
                        const src = (image.getAttribute('src') || '') + ' ' + (image.getAttribute('alt') || '');
                        if (/(Architecture-UML|Architecture-Overview|Architecture-ERD)/i.test(src)) {
                            const ratio = image.naturalHeight / image.naturalWidth;
                            if (ratio > 1.6) {
                                issues.push({
                                    kind: 'diagram-aspect-ratio-risk',
                                    message: `Architecture diagram is too tall/narrow for A4 readability (aspect ratio ${ratio.toFixed(2)} > 1.60): ${image.getAttribute('alt') || image.getAttribute('src')}`,
                                });
                            }
                        }
                    }
                }
                for (const element of document.querySelectorAll('table, pre, .code-block, .embedded-img')) {
                    const style = getComputedStyle(element);
                    if (element.scrollWidth > element.clientWidth + 2) {
                        issues.push({ kind: 'horizontal-overflow', message: element.tagName.toLowerCase(), className: element.className });
                    }
                    if (style.overflowY !== 'visible' && element.scrollHeight > element.clientHeight + 2) {
                        issues.push({ kind: 'vertical-clipping', message: element.tagName.toLowerCase(), className: element.className });
                    }
                }

                // Table column clipping & unbroken method/column identifier checks
                const identTokenRe = /[A-Za-z_][A-Za-z0-9_.*<>()\\[\\]-]{2,}/g;
                const anyWordRe = /\\S+/g;
                const reportedWraps = new Set();

                for (const table of document.querySelectorAll('table')) {
                    const tableRect = table.getBoundingClientRect();
                    const headerPreview = Array.from(table.querySelectorAll('th')).map(h => h.textContent.trim()).join(' | ').slice(0, 100);
                    const computedZoom = parseFloat(table.style.zoom || getComputedStyle(table).zoom || '1');
                    if (!Number.isNaN(computedZoom) && computedZoom > 0 && computedZoom < 0.85) {
                        issues.push({
                            kind: 'table-over-shrunk',
                            message: `Table was shrunk too aggressively for A4 print (zoom=${computedZoom.toFixed(2)} < 0.85): ${headerPreview}`,
                        });
                    }
                    if (tableRect.width > viewportWidth + 2 || tableRect.right > viewportWidth + 2 || tableRect.left < -2) {
                        issues.push({
                            kind: 'table-column-clipped',
                            message: `Table exceeds A4 printable width (${Math.round(tableRect.width)}px > ${viewportWidth}px): ${headerPreview}`,
                        });
                    }

                    for (const cell of table.querySelectorAll('th, td')) {
                        const cellRect = cell.getBoundingClientRect();
                        const cellText = (cell.textContent || '').trim();
                        if (cell.scrollWidth > cell.clientWidth + 2 || cellRect.right > viewportWidth + 2 || cellRect.left < -2) {
                            issues.push({
                                kind: 'table-column-clipped',
                                message: `Table ${cell.tagName.toLowerCase()} column clipped/overflowed: '${cellText.slice(0, 60)}'`,
                            });
                        }

                        // 1. Check short single-token <code> elements inside table cells (method names, column names, identifiers)
                        for (const codeEl of cell.querySelectorAll('code')) {
                            const codeText = (codeEl.textContent || '').trim();
                            if (!codeText || /\\s/.test(codeText) || codeText.length > 32) continue;
                            const range = document.createRange();
                            range.selectNodeContents(codeEl);
                            if (countVisualLines(range.getClientRects()) > 1) {
                                const key = 'code:' + codeText;
                                if (!reportedWraps.has(key)) {
                                    reportedWraps.add(key);
                                    issues.push({
                                        kind: 'table-identifier-wrapped',
                                        message: `Method/column identifier wrapped across lines in table cell: '${codeText}'`,
                                    });
                                }
                            }
                        }

                        // 2. Check plain text nodes inside <th> (column names) and <td> (method/column identifiers)
                        const isHeader = cell.tagName.toLowerCase() === 'th';
                        const walker = document.createTreeWalker(cell, NodeFilter.SHOW_TEXT);
                        let node;
                        while ((node = walker.nextNode())) {
                            if (node.parentElement && node.parentElement.closest('code')) continue;
                            const val = node.nodeValue || '';
                            const regex = isHeader ? anyWordRe : identTokenRe;
                            regex.lastIndex = 0;
                            let match;
                            while ((match = regex.exec(val)) !== null) {
                                const token = match[0];
                                const range = document.createRange();
                                range.setStart(node, match.index);
                                range.setEnd(node, match.index + token.length);
                                if (countVisualLines(range.getClientRects()) > 1) {
                                    const key = (isHeader ? 'th:' : 'td:') + token;
                                    if (!reportedWraps.has(key)) {
                                        reportedWraps.add(key);
                                        issues.push({
                                            kind: 'table-identifier-wrapped',
                                            message: `Table ${isHeader ? 'column name' : 'method/column identifier'} broke across lines: '${token}'`,
                                        });
                                    }
                                }
                            }
                        }
                    }
                }

                if (document.documentElement.scrollWidth > document.documentElement.clientWidth + 2) {
                    issues.push({ kind: 'document-overflow', message: 'The generated book is wider than the print viewport.' });
                }

                // UML / ERD diagram page-split prevention check (single A4 printable height ~= 994px; cap at 930px so no UML class or ERD slices across two pages; code blocks are allowed to span pages)
                const A4_MAX_DIAGRAM_HEIGHT = 930;
                for (const diag of document.querySelectorAll('img, svg, .diagram-block, .uml-diagram, .erd-diagram, .uml-class-card, .erd-entity-card')) {
                    const rect = diag.getBoundingClientRect();
                    if (rect.height > A4_MAX_DIAGRAM_HEIGHT) {
                        const label = diag.getAttribute('alt') || diag.getAttribute('src') || diag.className || diag.tagName.toLowerCase();
                        issues.push({
                            kind: 'diagram-page-split-risk',
                            message: `UML/ERD diagram or image exceeds single A4 page height (${Math.round(rect.height)}px > ${A4_MAX_DIAGRAM_HEIGHT}px) and will split across two pages: '${String(label).slice(0, 80)}'`,
                        });
                    }
                    const style = getComputedStyle(diag);
                    const isStructuredDiag = diag.matches('.diagram-block, .uml-diagram, .erd-diagram, .uml-class-card, .erd-entity-card');
                    if (isStructuredDiag && style.breakInside !== 'avoid' && style.pageBreakInside !== 'avoid') {
                        issues.push({
                            kind: 'diagram-page-split-risk',
                            message: `UML/ERD block lacks 'break-inside: avoid' and may split a class or entity across pages: '${diag.className}'`,
                        });
                    }
                }

                // Clickable links check: catch bare unlinked URLs in prose/tables outside <a>, <code>, <pre>, <script>, <style>
                const bareUrlRe = /https?:\\/\\/[^\\s<>"']+/g;
                const reportedBareUrls = new Set();
                if (document.body) {
                    const textWalker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
                    let tNode;
                    while ((tNode = textWalker.nextNode())) {
                        const parent = tNode.parentElement;
                        if (!parent || parent.closest('a, code, pre, script, style')) continue;
                        const textVal = tNode.nodeValue || '';
                        bareUrlRe.lastIndex = 0;
                        let uMatch;
                        while ((uMatch = bareUrlRe.exec(textVal)) !== null) {
                            const rawUrl = uMatch[0];
                            if (!reportedBareUrls.has(rawUrl)) {
                                reportedBareUrls.add(rawUrl);
                                issues.push({
                                    kind: 'unlinked-bare-url',
                                    message: `Bare URL is plain text instead of a clickable <a href> link: '${rawUrl}'`,
                                });
                            }
                        }
                    }
                }

                // Anchor link syntax validation
                for (const anchor of document.querySelectorAll('a[href]')) {
                    const href = (anchor.getAttribute('href') || '').trim();
                    if (!href || href === '#') {
                        issues.push({ kind: 'invalid-link', message: `Empty or placeholder anchor href: '${href}'` });
                        continue;
                    }
                    if (/^https?:\\/\\//i.test(href)) {
                        if (/\\s/.test(href) || (href.endsWith(')') && !href.includes('('))) {
                            issues.push({ kind: 'invalid-link', message: `Malformed external URL in <a href>: '${href}'` });
                            continue;
                        }
                        try {
                            const parsed = new URL(href);
                            if (!parsed.hostname || !parsed.hostname.includes('.')) {
                                if (parsed.hostname !== 'localhost') {
                                    issues.push({ kind: 'invalid-link', message: `External URL missing valid host: '${href}'` });
                                }
                            }
                        } catch {
                            issues.push({ kind: 'invalid-link', message: `Unparseable URL in <a href>: '${href}'` });
                        }
                    }
                }

                // Raw Mermaid source leak check: Mermaid diagrams must be rendered as visual images in PDF, never raw code
                for (const unrendered of document.querySelectorAll('.mermaid-render-target')) {
                    issues.push({
                        kind: 'raw-mermaid-in-pdf',
                        message: 'Unrendered Mermaid diagram placeholder found in HTML/PDF; render Mermaid to PNG image.',
                    });
                }
                const rawMermaidRe = /^\\s*(?:flowchart\\s+(?:TD|TB|LR|RL|BT)|graph\\s+(?:TD|TB|LR|RL|BT)|classDiagram|erDiagram|sequenceDiagram|stateDiagram(?:-v2)?)\\b/i;
                for (const block of document.querySelectorAll('.code-block, pre')) {
                    const langBadge = block.querySelector ? block.querySelector('.code-lang') : null;
                    const langText = langBadge ? (langBadge.textContent || '').trim().toUpperCase() : '';
                    const preEl = block.tagName.toLowerCase() === 'pre' ? block : block.querySelector('pre');
                    const preText = preEl ? (preEl.textContent || '') : '';
                    if (langText === 'MERMAID' || rawMermaidRe.test(preText)) {
                        issues.push({
                            kind: 'raw-mermaid-in-pdf',
                            message: 'Raw Mermaid source code detected in PDF HTML; Mermaid blocks must be converted into visual images (keep raw Mermaid only in Learning/*.md).',
                        });
                    }
                }

                return issues;
            }"""
        )
        browser.close()
    return issues


def validate_external_links(html_path: Path, offline: bool = False) -> list[dict[str, object]]:
    """Verify external http(s):// <a href> URLs are syntactically valid and reachable when online."""
    issues: list[dict[str, object]] = []
    if not html_path.is_file():
        return issues

    html_text = html_path.read_text(encoding="utf-8", errors="ignore")
    hrefs = sorted(set(re.findall(r'<a\b[^>]*\bhref\s*=\s*"(https?://[^"]+)"', html_text, re.IGNORECASE)))
    if not hrefs or offline:
        return issues

    skip_hosts = {"localhost", "127.0.0.1", "0.0.0.0", "10.0.2.2", "example.com", "www.example.com"}
    headers = {"User-Agent": "Mozilla/5.0 (compatible; MAUI-Learning-Book-Validator/1.5.8)"}

    for url in hrefs:
        parsed = urllib.parse.urlparse(url)
        host = (parsed.hostname or "").lower()
        if not host or host in skip_hosts or host.endswith(".local"):
            continue
        status_code: int | None = None
        last_error: str | None = None
        for method in ("HEAD", "GET"):
            try:
                req = urllib.request.Request(url, headers=headers, method=method)
                with urllib.request.urlopen(req, timeout=4.0) as resp:
                    status_code = getattr(resp, "status", 200)
                    break
            except urllib.error.HTTPError as http_err:
                status_code = http_err.code
                if method == "HEAD" and http_err.code in (403, 405, 501):
                    continue
                break
            except Exception as err:
                last_error = str(err)
                break

        if status_code is not None:
            # 404 / 410 / 400 indicate broken URLs; 403 / 429 may be anti-bot gates on valid docs
            if status_code in (400, 404, 410) or status_code >= 500:
                issues.append({"kind": "broken-link", "message": f"External link returned HTTP {status_code}: {url}"})
        elif last_error:
            issues.append({"kind": "broken-link", "message": f"External link unreachable ({last_error}): {url}"})

    return issues


def validate_internal_doc_links(docs_dir: Path | None, html_path: Path, pdf_path: Path) -> list[dict[str, object]]:
    """Verify internal links across Docs HTML & PDF outputs never point to .md, Learning/, file://, or missing targets."""
    issues: list[dict[str, object]] = []
    html_files: list[Path] = []
    pdf_files: list[Path] = []
    seen_html: set[Path] = set()
    seen_pdf: set[Path] = set()

    def add_html(p: Path) -> None:
        if p.is_file():
            rp = p.resolve()
            if rp not in seen_html:
                seen_html.add(rp)
                html_files.append(rp)

    def add_pdf(p: Path) -> None:
        if p.is_file():
            rp = p.resolve()
            if rp not in seen_pdf:
                seen_pdf.add(rp)
                pdf_files.append(rp)

    add_html(html_path)
    add_pdf(pdf_path)
    if docs_dir is not None and docs_dir.is_dir():
        for sub in ("Guides", "Diagrams"):
            sub_dir = docs_dir / sub
            if sub_dir.is_dir():
                for p in sorted(sub_dir.glob("*.html")):
                    add_html(p)
                for p in sorted(sub_dir.glob("*.pdf")):
                    add_pdf(p)

    def check_target(source_file: Path, raw_target: str, is_absolute_file_ref: bool = False) -> None:
        target = raw_target.strip()
        if not target or target.startswith("#"):
            return
        low = target.lower()
        if low.startswith(("http://", "https://", "mailto:", "tel:", "data:", "javascript:")):
            return

        src_label = source_file.name
        if low.startswith("file://") or is_absolute_file_ref:
            issues.append({
                "kind": "absolute-file-link",
                "message": f"{src_label}: internal link uses absolute file path '{target}' instead of a relative Docs/ link.",
            })
            return

        path_part = target.split("#", 1)[0]
        norm = urllib.parse.unquote(path_part).replace("\\", "/")
        low_norm = norm.lower()

        if "/learning/" in low_norm or low_norm.startswith("learning/"):
            issues.append({
                "kind": "old-learning-link",
                "message": f"{src_label}: internal link points into Learning/ ('{target}') instead of Docs/.",
            })
            return

        if low_norm.endswith(".md"):
            issues.append({
                "kind": "internal-md-link",
                "message": f"{src_label}: internal link points to a Markdown source file ('{target}') instead of a Docs/ PDF/HTML file.",
            })
            return

        if low_norm.endswith(".pdf") or low_norm.endswith(".html"):
            resolved = (source_file.parent / norm).resolve()
            if not resolved.is_file():
                issues.append({
                    "kind": "broken-internal-link",
                    "message": f"{src_label}: relative internal link target does not exist ('{target}' -> '{resolved}').",
                })

    for hf in html_files:
        text = hf.read_text(encoding="utf-8", errors="ignore")
        for href in re.findall(r'<a\b[^>]*\bhref\s*=\s*"([^"]+)"', text, re.IGNORECASE):
            check_target(hf, href)

    if pdf_files:
        try:
            try:
                import pymupdf as fitz
            except ImportError:
                import fitz
        except ImportError:
            fitz = None  # Handled by validate_pdf

        if fitz is not None:
            for pf in pdf_files:
                doc = fitz.open(pf)
                try:
                    for page in doc:
                        for link in page.get_links():
                            kind = link.get("kind")
                            uri = str(link.get("uri") or "").strip()
                            file_ref = str(link.get("file") or "").strip()
                            if kind == fitz.LINK_URI and uri:
                                check_target(pf, uri)
                            elif kind in (fitz.LINK_GOTOR, fitz.LINK_LAUNCH) and file_ref:
                                is_abs = Path(file_ref).is_absolute() or bool(re.match(r"^[A-Za-z]:[\\/]", file_ref))
                                check_target(pf, file_ref, is_absolute_file_ref=is_abs)
                finally:
                    doc.close()

    return issues


def validate_pdf(pdf_path: Path, placeholders: tuple[str, ...], html_path: Path | None = None) -> list[dict[str, object]]:
    try:
        try:
            import pymupdf as fitz
        except ImportError:
            import fitz
    except ImportError as error:
        raise RuntimeError("PyMuPDF is required. Run: python -m pip install -r Scripts/Learning-Book-Requirements.txt") from error

    if not pdf_path.is_file() or pdf_path.stat().st_size == 0:
        return [{"kind": "missing-pdf", "message": f"Generated PDF was not found or is empty: {pdf_path}"}]

    issues: list[dict[str, object]] = []
    document = fitz.open(pdf_path)
    if document.page_count == 0:
        issues.append({"kind": "empty-pdf", "message": "The PDF has no pages."})

    pdf_uri_links: set[str] = set()
    for index, page in enumerate(document, start=1):
        page_text = page.get_text("text")
        blocks = page.get_text("blocks")
        has_images = bool(page.get_images(full=True))
        if not page_text.strip() and not has_images:
            issues.append({"kind": "blank-page", "page": index, "message": "The page has no text or images."})

        for link in page.get_links():
            uri = link.get("uri")
            if isinstance(uri, str) and uri.strip():
                pdf_uri_links.add(uri.strip())

        for block in blocks:
            x0, y0, x1, y1, text, *_ = block
            if text.strip() and (x0 < -1 or y0 < -1 or x1 > page.rect.width + 1 or y1 > page.rect.height + 1):
                issues.append({"kind": "text-outside-page", "page": index, "message": text.strip()[:80]})

        for placeholder in placeholders:
            if placeholder and placeholder in page_text:
                issues.append({"kind": "placeholder", "page": index, "message": placeholder})

    document.close()

    if html_path is not None and html_path.is_file():
        html_text = html_path.read_text(encoding="utf-8", errors="ignore")
        html_ext_links = set(re.findall(r'<a\b[^>]*\bhref\s*=\s*"(https?://[^"]+)"', html_text, re.IGNORECASE))
        if html_ext_links and not pdf_uri_links:
            issues.append(
                {
                    "kind": "pdf-missing-link-annotations",
                    "message": "HTML contains external <a href> links, but the compiled PDF has zero clickable URI link annotations.",
                }
            )

    return issues


_GUIDE_NEW_MARKER_RE = re.compile(r"^\s*(?://|#|<!--)\s*\[NEW-(START|END)\]\s*(?:-->)?\s*$")
_GUIDE_COMPLETE_MARKER_RE = re.compile(r"^\s*<!--\s*\[COMPLETE-FILE\]\s*-->\s*$", re.IGNORECASE)
_GUIDE_FENCE_OPEN_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
_GUIDE_HEADING_RE = re.compile(r"^\s*(#{1,6})\s+(.+?)\s*$")
_GUIDE_COMPLETE_HEADING_RE = re.compile(r"(הקוד\s+המלא|הקובץ\s+המלא|complete\s+assembled)", re.IGNORECASE)
_GUIDE_NON_COMPLETE_HEADING_RE = re.compile(r"(שלב\s+[א-ת]'|דוגמה\s+חלקית|partial\s+snippet)", re.IGNORECASE)
_GUIDE_OMISSION_PLACEHOLDER_RE = re.compile(
    r"(?://\s*\.\.\.\s*הושמט|/\*\s*\.\.\.\s*\*/|<!--\s*\.\.\.\s*-->|<!--\s*שלב\s+[א-ת]'|(?:<!--|//)\s*שורה\s+\d+\s*:)",
    re.IGNORECASE,
)
_GUIDE_IMAGE_RE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")


def _is_valid_image_file(path: Path) -> bool:
    """Verify non-empty image file with a valid PNG/JPEG/GIF/WEBP/BMP/SVG header."""
    try:
        if path.stat().st_size <= 0:
            return False
        head = path.read_bytes()[:512]
    except OSError:
        return False
    if head.startswith(b"\x89PNG\r\n\x1a\n") or head.startswith(b"\xff\xd8\xff"):
        return True
    if head.startswith((b"GIF87a", b"GIF89a")) or head.startswith(b"BM"):
        return True
    if len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return True
    if path.suffix.lower() == ".svg":
        return "<svg" in head.decode("utf-8", errors="ignore").lstrip().lower()
    return False


def _extract_markdown_image_target(raw_target: str) -> str:
    """Extract Markdown image path while preserving spaces and stripping optional title."""
    raw_t = raw_target.strip()
    if raw_t.startswith("<") and ">" in raw_t:
        return raw_t[1:raw_t.index(">")].strip()
    return re.sub(r'\s+(?:"[^"]*"|\'[^\']*\')\s*$', "", raw_t).strip()


def validate_guide_markdown_file(
    md_path: Path,
    display_label: str | None = None,
    strict_guides: bool = False,
    strict_fence_language: bool | None = None,
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Deterministically lint a Markdown learning guide.

    Returns (issues, warnings). To preserve full Minor-release backward compatibility with
    v1.14.2 student projects, missing-fence-language and placeholder-in-complete-file default
    to non-blocking warnings (exit 0) and are promoted to blocking issues when
    strict_guides=True / --strict-guides is enabled.
    """
    strict = strict_guides or bool(strict_fence_language)
    issues: list[dict[str, object]] = []
    warnings: list[dict[str, object]] = []
    label = display_label or md_path.name
    text = md_path.read_text(encoding="utf-8", errors="ignore")

    in_fence = False
    fence_char = "`"
    fence_len = 0
    fence_start_line = 0
    open_hl_line: int | None = None
    complete_heading_level: int | None = None
    explicit_complete_next = False
    fence_is_complete = False

    for line_no, line in enumerate(text.splitlines(), start=1):
        if not in_fence:
            if _GUIDE_COMPLETE_MARKER_RE.match(line):
                explicit_complete_next = True
                continue

            h_match = _GUIDE_HEADING_RE.match(line)
            if h_match:
                h_level = len(h_match.group(1))
                h_text = h_match.group(2)
                explicit_complete_next = False
                if _GUIDE_COMPLETE_HEADING_RE.search(h_text):
                    complete_heading_level = h_level
                elif complete_heading_level is not None and (
                    h_level <= complete_heading_level or _GUIDE_NON_COMPLETE_HEADING_RE.search(h_text)
                ):
                    complete_heading_level = None
                continue

            f_match = _GUIDE_FENCE_OPEN_RE.match(line)
            if f_match:
                in_fence = True
                fence_token = f_match.group(1)
                fence_char = fence_token[0]
                fence_len = len(fence_token)
                fence_start_line = line_no
                open_hl_line = None
                fence_is_complete = explicit_complete_next or (complete_heading_level is not None)
                explicit_complete_next = False
                info = f_match.group(2).strip()
                if not info:
                    entry: dict[str, object] = {
                        "kind": "missing-fence-language",
                        "message": f"{label}:{line_no}: fenced code block is missing an explicit language tag (e.g. csharp, xml, text).",
                    }
                    if strict:
                        issues.append(entry)
                    else:
                        warnings.append(entry)
                continue

            for raw_target in _GUIDE_IMAGE_RE.findall(line):
                target = _extract_markdown_image_target(raw_target)
                if not target or target.startswith(("http://", "https://", "data:")):
                    continue
                norm = urllib.parse.unquote(target.split("#", 1)[0]).replace("\\", "/")
                resolved = (md_path.parent / norm).resolve()
                if not resolved.is_file():
                    issues.append({
                        "kind": "missing-guide-image",
                        "message": f"{label}:{line_no}: referenced guide image does not exist ('{target}').",
                    })
                elif not _is_valid_image_file(resolved):
                    issues.append({
                        "kind": "corrupt-guide-image",
                        "message": f"{label}:{line_no}: referenced guide image is empty or has an invalid image header ('{target}').",
                    })
        else:
            close_re = re.compile(rf"^\s*{re.escape(fence_char)}{{{fence_len},}}\s*$")
            if close_re.match(line):
                if open_hl_line is not None:
                    issues.append({
                        "kind": "unbalanced-highlight-markers",
                        "message": f"{label}:{open_hl_line}: unclosed [NEW-START] inside code block (opened at line {fence_start_line}, closed at line {line_no}).",
                    })
                in_fence = False
                fence_len = 0
                open_hl_line = None
                fence_is_complete = False
                continue

            m_match = _GUIDE_NEW_MARKER_RE.match(line)
            if m_match:
                kind = m_match.group(1)
                if kind == "START":
                    if open_hl_line is not None:
                        issues.append({
                            "kind": "unbalanced-highlight-markers",
                            "message": f"{label}:{line_no}: nested [NEW-START] before closing previous [NEW-START] from line {open_hl_line}.",
                        })
                    else:
                        open_hl_line = line_no
                else:
                    if open_hl_line is None:
                        issues.append({
                            "kind": "unbalanced-highlight-markers",
                            "message": f"{label}:{line_no}: [NEW-END] found without a matching [NEW-START].",
                        })
                    else:
                        open_hl_line = None
                continue

            if fence_is_complete and _GUIDE_OMISSION_PLACEHOLDER_RE.search(line):
                ph_entry: dict[str, object] = {
                    "kind": "placeholder-in-complete-file",
                    "message": f"{label}:{line_no}: omission placeholder found inside a complete-file section ('{line.strip()[:80]}').",
                }
                if strict:
                    issues.append(ph_entry)
                else:
                    warnings.append(ph_entry)

    if in_fence and open_hl_line is not None:
        issues.append({
            "kind": "unbalanced-highlight-markers",
            "message": f"{label}:{open_hl_line}: unclosed [NEW-START] in unclosed code block.",
        })

    return issues, warnings


def validate_guide_markdown_files(
    project_root: Path,
    strict_guides: bool = False,
    strict_fence_language: bool | None = None,
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Run validate_guide_markdown_file across all Learning/Guides/*.md files (excluding README.md)."""
    guides_dir = project_root / "Learning" / "Guides"
    if not guides_dir.is_dir():
        return [], []
    all_issues: list[dict[str, object]] = []
    all_warnings: list[dict[str, object]] = []
    for md_file in sorted(guides_dir.glob("*.md")):
        if md_file.name.lower() == "readme.md":
            continue
        file_issues, file_warnings = validate_guide_markdown_file(
            md_file,
            display_label=f"Learning/Guides/{md_file.name}",
            strict_guides=strict_guides or bool(strict_fence_language),
        )
        all_issues.extend(file_issues)
        all_warnings.extend(file_warnings)
    return all_issues, all_warnings


def main() -> int:
    args = parse_args()
    html_path = Path(args.html).resolve()
    pdf_path = Path(args.pdf).resolve()
    report_path = Path(args.report).resolve()
    report_path.parent.mkdir(parents=True, exist_ok=True)

    if args.project_root:
        project_root = Path(args.project_root).resolve()
    elif pdf_path.parent.name.lower() == "docs":
        cand = pdf_path.parent.parent.resolve()
        if not (cand / "Learning").is_dir() and (cand.parent / "Learning").is_dir():
            project_root = cand.parent.resolve()
        else:
            project_root = cand
    elif pdf_path.parent.name.lower() == "learning":
        project_root = pdf_path.parent.parent.resolve()
    else:
        project_root = Path.cwd().resolve()

    docs_dir = pdf_path.parent if pdf_path.parent.name.lower() == "docs" else None
    report: dict[str, object] = {"html": str(html_path), "pdf": str(pdf_path), "issues": [], "warnings": []}
    report["issues"].extend(validate_screens_and_pdf_freshness(project_root, pdf_path))
    guide_issues, guide_warnings = validate_guide_markdown_files(project_root, strict_guides=args.strict_guides)
    report["issues"].extend(guide_issues)
    report["warnings"].extend(guide_warnings)
    try:
        report["issues"].extend(validate_html(html_path))
        report["issues"].extend(validate_external_links(html_path, offline=args.offline))
        report["issues"].extend(validate_internal_doc_links(docs_dir, html_path, pdf_path))
        report["issues"].extend(validate_pdf(pdf_path, tuple(DEFAULT_PLACEHOLDERS) + tuple(args.placeholder), html_path=html_path))
    except RuntimeError as error:
        report["issues"].append({"kind": "dependency", "message": str(error)})

    report["passed"] = not report["issues"]
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    for warn in report["warnings"]:
        print(f"[WARN] {warn['kind']}: {warn['message']}", file=sys.stderr)
    if report["passed"]:
        print(f"PASS: learning-book validation report written to {report_path}")
        return 0

    print(f"FAIL: {len(report['issues'])} validation issue(s); see {report_path}", file=sys.stderr)
    for issue in report["issues"]:
        print(f"- {issue['kind']}: {issue['message']}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
