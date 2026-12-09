#!/usr/bin/env python3
"""
Generate-Architecture-Diagrams.py
---------------------------------
Cross-platform (Windows / macOS / Linux) architecture diagram and prompt generator for .NET MAUI projects.
Scans the project's C# and XAML files to automatically produce:
1. `Learning/Diagrams/Screen-Flow.mmd` (Mermaid Screen Flow Diagram from AppShell & GoToAsync routes)
2. `Learning/Diagrams/Architecture-UML.mmd` (Mermaid UML Class Diagram with properties, methods, inheritance, composition & DI)
3. `Learning/Diagrams/Architecture-Diagram-Prompts.md` (Ready-to-paste prompts + Mermaid sources for the student's Project Portfolio)
4. `Learning/Diagrams/Architecture-Preview.html` (Self-contained visual SVG preview of both diagrams)
5. Optional PNG snapshots (`Learning/Images/Screen-Flow.png` and `Learning/Images/Architecture-UML.png`) if Playwright Chromium is available.
"""

from __future__ import annotations

import argparse
import html
import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


def strip_comments(code: str) -> str:
    code = re.sub(r"/\*[\s\S]*?\*/", "", code)
    return re.sub(r"//.*$", "", code, flags=re.MULTILINE)


def is_test_source(cs_file: Path, project_root: Path) -> bool:
    try:
        parts = cs_file.relative_to(project_root).parts
    except ValueError:
        parts = cs_file.parts
    for part in parts[:-1]:
        low = part.lower()
        if low in {"tests", "test", "fakes", "mocks"} or low.endswith(".tests") or low.endswith(".test"):
            return True
    stem_low = cs_file.stem.lower()
    return stem_low.endswith("tests") or stem_low.endswith("test")


def scan_classes(project_root: Path) -> list[dict[str, object]]:
    classes: list[dict[str, object]] = []
    cs_files = [
        p for p in sorted(project_root.rglob("*.cs"))
        if "/bin/" not in p.as_posix()
        and "/obj/" not in p.as_posix()
        and "/Scripts/" not in p.as_posix()
        and "/Platforms/" not in p.as_posix()
        and not is_test_source(p, project_root)
    ]

    class_re = re.compile(
        r"\b(public|internal)\s+(?:partial\s+|abstract\s+|sealed\s+|static\s+)*(class|interface)\s+([A-Za-z_][A-Za-z0-9_]*)(?:\s*:\s*([^{]+))?"
    )
    prop_re = re.compile(
        r"\bpublic\s+(?:virtual\s+|override\s+|static\s+)?([A-Za-z0-9_<>,\.\?\[\]]+)\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{\s*get;"
    )
    method_re = re.compile(
        r"\bpublic\s+(?:async\s+|virtual\s+|override\s+|static\s+)*([A-Za-z0-9_<>,\.\?\[\]]+)\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(([^)]*)\)"
    )

    for cs_file in cs_files:
        text = strip_comments(cs_file.read_text(encoding="utf-8", errors="ignore"))
        posix = cs_file.as_posix()
        layer = "Other"
        for candidate_layer in ("Models", "ViewModels", "Services", "Views", "Converters", "Drawables"):
            if f"/{candidate_layer}/" in posix:
                layer = candidate_layer
                break

        for m in class_re.finditer(text):
            _, kind, name, base_list = m.groups()
            if name in {"App", "MauiProgram", "Resource"}:
                continue
            bases = []
            if base_list:
                bases = [b.strip().split("<")[0].split(".")[-1] for b in base_list.split(",") if b.strip()]

            props = []
            for pm in prop_re.finditer(text):
                ptype, pname = pm.groups()
                props.append((pname, ptype.replace("<", "~").replace(">", "~")))

            methods = []
            deps = []
            for mm in method_re.finditer(text):
                ret_type, mname, params = mm.groups()
                if mname == name:
                    # Constructor dependencies
                    for param in params.split(","):
                        parts = param.strip().split()
                        if len(parts) >= 2:
                            dep_type = parts[0].split(".")[-1].replace("<", "~").replace(">", "~")
                            deps.append(dep_type)
                    continue
                methods.append((mname, ret_type.replace("<", "~").replace(">", "~")))

            # Also check primary constructor or field injections
            ctor_re = re.compile(rf"\bpublic\s+{re.escape(name)}\s*\(([^)]*)\)")
            for cm in ctor_re.finditer(text):
                for param in cm.group(1).split(","):
                    parts = param.strip().split()
                    if len(parts) >= 2:
                        dep_type = parts[0].split(".")[-1]
                        if dep_type not in deps:
                            deps.append(dep_type)

            classes.append(
                {
                    "name": name,
                    "kind": kind,
                    "layer": layer,
                    "file": str(cs_file.relative_to(project_root)),
                    "bases": bases,
                    "props": props[:8],
                    "methods": methods[:8],
                    "deps": deps,
                }
            )

    return classes


def scan_screen_flow(project_root: Path) -> tuple[list[str], list[tuple[str, str, str]]]:
    screens: set[str] = set()
    edges: list[tuple[str, str, str]] = []

    for xaml_file in sorted(project_root.rglob("*.xaml")):
        if "/bin/" in xaml_file.as_posix() or "/obj/" in xaml_file.as_posix():
            continue
        raw = xaml_file.read_text(encoding="utf-8", errors="ignore")
        if "<ContentPage" in raw:
            screens.add(xaml_file.stem)
        if xaml_file.name.lower() == "appshell.xaml":
            for m in re.finditer(r'ContentTemplate\s*=\s*"\{DataTemplate\s+(?:[A-Za-z0-9_]+:)?([A-Za-z0-9_]+)\}"', raw):
                target = m.group(1)
                screens.add(target)
                edges.append(("AppShell", target, "Shell Tab / Flyout"))

    for cs_file in sorted(project_root.rglob("*.cs")):
        if "/bin/" in cs_file.as_posix() or "/obj/" in cs_file.as_posix():
            continue
        text = strip_comments(cs_file.read_text(encoding="utf-8", errors="ignore"))
        src_name = cs_file.stem.replace("ViewModel", "Page")
        for m in re.finditer(r'GoToAsync\s*\(\s*(?:\$?"([^"]+)"|nameof\s*\(\s*([A-Za-z0-9_]+)\s*\))', text):
            route_lit, nameof_target = m.groups()
            target = nameof_target or route_lit or ""
            target = target.strip("/").split("?")[0]
            if target == "..":
                edges.append((src_name, "PreviousScreen", "Back (..)"))
            elif target:
                screens.add(target)
                edges.append((src_name, target, "GoToAsync"))

    if not screens:
        screens.add("MainPage")
    if not edges:
        for s in sorted(screens):
            edges.append(("AppShell", s, "Start Route"))

    return sorted(screens), edges


def build_uml_mermaid(classes: list[dict[str, object]]) -> str:
    lines = ["classDiagram", "  direction TB"]
    known_names = {str(c["name"]) for c in classes}

    if not classes:
        lines.append("  class MainPage {")
        lines.append("  }")
        lines.append("  class MainViewModel {")
        lines.append("    +bool IsLoading")
        lines.append("    +InitializeAsync() Task")
        lines.append("  }")
        lines.append("  MainPage --> MainViewModel : BindingContext")
        return "\n".join(lines) + "\n"

    for c in classes:
        cname = str(c["name"])
        lines.append(f"  class {cname} {{")
        if c["kind"] == "interface":
            lines.append("    <<interface>>")
        for pname, ptype in c["props"]:
            lines.append(f"    +{ptype} {pname}")
        for mname, rtype in c["methods"]:
            lines.append(f"    +{mname}() {rtype}")
        lines.append("  }")

    seen_rel: set[str] = set()
    for c in classes:
        cname = str(c["name"])
        for base in c["bases"]:
            if base in known_names or base in {"INotifyPropertyChanged", "ContentPage", "IDrawable"}:
                rel = f"  {base} <|-- {cname}"
                if rel not in seen_rel:
                    lines.append(rel)
                    seen_rel.add(rel)
        for dep in c["deps"]:
            if dep in known_names and dep != cname:
                rel = f"  {cname} ..> {dep} : DI"
                if rel not in seen_rel:
                    lines.append(rel)
                    seen_rel.add(rel)

    return "\n".join(lines) + "\n"


def build_screen_flow_mermaid(screens: list[str], edges: list[tuple[str, str, str]]) -> str:
    lines = ["flowchart TD", "  AppShell([\"AppShell (נקודת פתיחה וניווט)\"])"]
    seen_edges: set[tuple[str, str, str]] = set()
    for src, dst, label in edges:
        key = (src, dst, label)
        if key in seen_edges:
            continue
        seen_edges.add(key)
        lines.append(f"  {src} -->|\"{label}\"| {dst}")
    return "\n".join(lines) + "\n"


def classify_swimlane(c: dict[str, object]) -> str:
    """Group a scanned C# type into one of the 4 horizontal architecture swimlanes."""
    name = str(c.get("name", ""))
    layer = str(c.get("layer", "Other"))
    low = name.lower()
    if layer in {"Views", "Drawables", "Controls"} or low.endswith("page") or low == "appshell" or low.endswith("view"):
        return "views"
    if layer in {"ViewModels", "Converters"} or low.endswith("viewmodel") or low.endswith("converter"):
        return "viewmodels"
    if layer in {"Services", "Extensions", "Helpers"} or low.endswith("service") or low.endswith("repository") or low.endswith("constants") or low.endswith("extensions") or low == "mauiprogram" or str(c.get("kind", "")) == "interface":
        return "services"
    return "models"


def build_visual_overview_html(classes: list[dict[str, object]], screens: list[str]) -> str:
    """Build a dedicated wide 4-layer Architecture Overview diagram with DI Container & Unit Tests side column."""
    buckets: dict[str, list[str]] = {"views": [], "viewmodels": [], "services": [], "models": []}
    for c in classes:
        buckets[classify_swimlane(c)].append(str(c["name"]))

    def pills(items: list[str], fallback: str, cls: str) -> str:
        chosen = items[:8] if items else [fallback]
        return "".join(f'<span class="ov-pill {cls}" dir="ltr">{html.escape(x)}</span>' for x in chosen)

    return f"""<div class="ov-layout">
  <div class="ov-main">
    <div class="ov-layer ov-views">
      <div class="ov-layer-head"><span class="ov-tag">1. Views (UI / XAML)</span><span class="ov-sub" dir="ltr">AppShell &amp; ContentPages ({len(screens)})</span></div>
      <div class="ov-pills">{pills(buckets["views"] or screens, "MainPage", "pill-views")}</div>
    </div>
    <div class="flow-band"><span class="flow-band-text" dir="ltr">Data Binding (x:DataType) &#8596; ICommand / CanExecute</span></div>
    <div class="ov-layer ov-viewmodels">
      <div class="ov-layer-head"><span class="ov-tag">2. ViewModels (Presentation Logic)</span><span class="ov-sub" dir="ltr">INotifyPropertyChanged &amp; State</span></div>
      <div class="ov-pills">{pills(buckets["viewmodels"], "MainViewModel", "pill-vm")}</div>
    </div>
    <div class="flow-band"><span class="flow-band-text" dir="ltr">Constructor DI Injection &#8594; async / await</span></div>
    <div class="ov-layer ov-services">
      <div class="ov-layer-head"><span class="ov-tag">3. Services, Constants &amp; DI</span><span class="ov-sub" dir="ltr">Business Logic, APIs &amp; Persistence</span></div>
      <div class="ov-pills">{pills(buckets["services"], "DataService", "pill-svc")}</div>
    </div>
    <div class="flow-band"><span class="flow-band-text" dir="ltr">ORM / SQLite / JSON DTO Mapping &#8594; Models</span></div>
    <div class="ov-layer ov-models">
      <div class="ov-layer-head"><span class="ov-tag">4. Models &amp; DTOs (Domain Data)</span><span class="ov-sub" dir="ltr">Entities &amp; Transfer Objects</span></div>
      <div class="ov-pills">{pills(buckets["models"], "DomainModel", "pill-mod")}</div>
    </div>
  </div>
  <aside class="ov-side">
    <div class="ov-side-box ov-di">
      <div class="ov-side-title" dir="ltr">DI Container</div>
      <div class="ov-side-body" dir="ltr">MauiProgram.cs<br/>RegisterServices()<br/>RegisterViewModels()<br/>RegisterViews()</div>
    </div>
    <div class="ov-side-box ov-tests">
      <div class="ov-side-title" dir="ltr">Unit Tests (xUnit v3)</div>
      <div class="ov-side-body" dir="ltr">&lt;AppName&gt;.Tests<br/>ViewModels &amp; Services<br/>Offline Fakes (AAA)</div>
    </div>
  </aside>
</div>"""


def build_visual_flow_html(screens: list[str], edges: list[tuple[str, str, str]], classes: list[dict[str, object]]) -> str:
    """Build a dedicated wide SVG tree Screen Flow diagram from AppShell to color-coded screen cards and ViewModels."""
    vm_names = {str(c["name"]) for c in classes if classify_swimlane(c) == "viewmodels"}
    display_screens = [s for s in screens if s != "AppShell"] or ["MainPage"]
    display_screens = display_screens[:8]

    card_w = 190
    gap = 22
    total_w = max(920, len(display_screens) * (card_w + gap) + 40)
    svg_h = 220
    root_x = total_w // 2
    root_y = 44

    palette = [
        ("#eef2ff", "#4f46e5", "#312e81"),
        ("#f5f3ff", "#7c3aed", "#4c1d95"),
        ("#ecfeff", "#0891b2", "#164e63"),
        ("#f0fdf4", "#16a34a", "#14532d"),
        ("#fffbeb", "#d97706", "#78350f"),
        ("#fdf2f8", "#db2777", "#831843"),
    ]

    svg_lines: list[str] = []
    svg_nodes: list[str] = []
    start_x = (total_w - (len(display_screens) * card_w + (len(display_screens) - 1) * gap)) // 2

    for idx, scr in enumerate(display_screens):
        cx = start_x + idx * (card_w + gap) + card_w // 2
        card_x = start_x + idx * (card_w + gap)
        bg, border, fg = palette[idx % len(palette)]
        guess_vm = scr.replace("Page", "ViewModel") if scr.endswith("Page") else f"{scr}ViewModel"
        vm_label = guess_vm if guess_vm in vm_names else ("(BindingContext)" if not vm_names else guess_vm)

        svg_lines.append(
            f'<path d="M {root_x} {root_y + 22} C {root_x} 95, {cx} 80, {cx} 118" '
            f'fill="none" stroke="#64748b" stroke-width="2" marker-end="url(#arrowHead)" />'
        )
        svg_nodes.append(
            f'<g>'
            f'<rect x="{card_x}" y="122" width="{card_w}" height="78" rx="12" fill="{bg}" stroke="{border}" stroke-width="2"/>'
            f'<text x="{cx}" y="152" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="{fg}">{html.escape(scr)}</text>'
            f'<line x1="{card_x + 14}" y1="164" x2="{card_x + card_w - 14}" y2="164" stroke="{border}" stroke-opacity="0.35" stroke-width="1"/>'
            f'<text x="{cx}" y="184" text-anchor="middle" font-family="Consolas, monospace" font-size="11.5" fill="#475569">{html.escape(vm_label)}</text>'
            f'</g>'
        )

    nav_pills = []
    for src, dst, label in edges[:8]:
        nav_pills.append(
            f'<span class="nav-pill" dir="ltr"><strong>{html.escape(src)}</strong> &#8594; <strong>{html.escape(dst)}</strong> <em>({html.escape(label)})</em></span>'
        )
    nav_row = f'<div class="nav-edges-row"><span class="nav-row-title">Navigation Routes:</span> {"".join(nav_pills)}</div>' if nav_pills else ""

    svg = (
        f'<svg viewBox="0 0 {total_w} {svg_h}" width="100%" style="max-width:1320px;display:block;margin:0 auto;" xmlns="http://www.w3.org/2000/svg">'
        f'<defs><marker id="arrowHead" markerWidth="10" markerHeight="7" refX="9" refY="3.5" orient="auto">'
        f'<polygon points="0 0, 10 3.5, 0 7" fill="#64748b"/></marker></defs>'
        f'{"".join(svg_lines)}'
        f'<rect x="{root_x - 105}" y="{root_y - 22}" width="210" height="44" rx="12" fill="#0f172a"/>'
        f'<text x="{root_x}" y="{root_y + 5}" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="15" font-weight="700" fill="#ffffff">AppShell (Shell Navigation)</text>'
        f'{"".join(svg_nodes)}'
        f'</svg>'
    )
    return f'<div class="diagram-visual" dir="ltr">{svg}{nav_row}</div>'


def build_visual_uml_html(classes: list[dict[str, object]]) -> str:
    """Build a wide 4-Swimlane horizontal UML class diagram with flow bands and LTR-isolated legend."""
    if not classes:
        classes = [
            {
                "name": "MainPage",
                "kind": "class",
                "layer": "Views",
                "bases": ["ContentPage"],
                "props": [],
                "methods": [("InitializeComponent", "void")],
                "deps": ["MainViewModel"],
            },
            {
                "name": "MainViewModel",
                "kind": "class",
                "layer": "ViewModels",
                "bases": ["INotifyPropertyChanged"],
                "props": [("IsLoading", "bool")],
                "methods": [("InitializeAsync", "Task")],
                "deps": [],
            },
        ]

    lanes: dict[str, list[dict[str, object]]] = {"views": [], "viewmodels": [], "services": [], "models": []}
    for c in classes:
        lanes[classify_swimlane(c)].append(c)

    lane_specs = [
        ("views", "Views (UI / XAML)", "lane-views", "Data Binding &amp; ICommand"),
        ("viewmodels", "ViewModels (Presentation &amp; State)", "lane-vm", "DI Injection (Interfaces &amp; Services)"),
        ("services", "Services, Constants &amp; DI", "lane-svc", "ORM / SQL / API Mapping"),
        ("models", "Models &amp; DTOs (Domain Data)", "lane-mod", ""),
    ]

    def render_card(c: dict[str, object], lane_key: str) -> str:
        cname = str(c["name"])
        is_dto = lane_key == "models" and ("dto" in cname.lower() or "request" in cname.lower() or "response" in cname.lower())
        card_cls = "uml-card card-dto" if is_dto else f"uml-card card-{lane_key}"
        stereotype = "&lt;&lt;interface&gt;&gt; " if c.get("kind") == "interface" else ("&lt;&lt;DTO&gt;&gt; " if is_dto else "")
        props_list = list(c.get("props", []))[:4]
        methods_list = list(c.get("methods", []))[:4]
        props_html = "".join(
            f'<div class="uml-member">+ {html.escape(ptype)} <strong>{html.escape(pname)}</strong></div>'
            for pname, ptype in props_list
        )
        methods_html = "".join(
            f'<div class="uml-member">+ <strong>{html.escape(mname)}()</strong> : {html.escape(rtype)}</div>'
            for mname, rtype in methods_list
        )
        sections = ""
        if props_html:
            sections += f'<div class="uml-section">{props_html}</div>'
        if methods_html:
            sections += f'<div class="uml-section">{methods_html}</div>'
        if not sections:
            sections = '<div class="uml-section"><div class="uml-empty">(structural type)</div></div>'
        return (
            f'<div class="{card_cls}" dir="ltr">'
            f'<div class="uml-header"><div class="uml-title">{stereotype}{html.escape(cname)}</div></div>'
            f'{sections}'
            f'</div>'
        )

    swimlane_blocks: list[str] = []
    for lane_key, lane_title, lane_css, next_flow in lane_specs:
        lane_items = lanes[lane_key]
        if not lane_items:
            continue
        cards_html = "".join(render_card(c, lane_key) for c in lane_items[:6])
        swimlane_blocks.append(
            f'<div class="swimlane {lane_css}">'
            f'<div class="swimlane-label" dir="ltr">{lane_title}</div>'
            f'<div class="swimlane-cards">{cards_html}</div>'
            f'</div>'
        )
        if next_flow:
            swimlane_blocks.append(
                f'<div class="flow-band"><span class="flow-band-text" dir="ltr">&#8595; {next_flow} &#8595;</span></div>'
            )

    # Remove trailing flow band if last non-empty lane was followed by one
    if swimlane_blocks and 'class="flow-band"' in swimlane_blocks[-1]:
        swimlane_blocks.pop()

    legend = (
        '<div class="uml-legend">'
        '<span class="leg-item"><span class="leg-dot dot-views"></span>Views</span>'
        '<span class="leg-item"><span class="leg-dot dot-vm"></span>ViewModels</span>'
        '<span class="leg-item"><span class="leg-dot dot-svc"></span>Services / DI</span>'
        '<span class="leg-item"><span class="leg-dot dot-mod"></span>Models</span>'
        '<span class="leg-item"><span class="leg-dot dot-dto"></span>DTOs</span>'
        '<span class="leg-sep">|</span>'
        '<span class="leg-rel" dir="ltr">&#9472;&#9472;&#9655; Inheritance / Implements</span>'
        '<span class="leg-rel" dir="ltr">&#9548;&#9548;&#9655; DI Dependency</span>'
        '<span class="leg-rel" dir="ltr">1:N / M:N Associations</span>'
        '</div>'
    )
    return f'<div class="diagram-visual" dir="ltr">{"".join(swimlane_blocks)}{legend}</div>'


def capture_diagram_images(html_path: Path, images_dir: Path) -> list[Path]:
    """Render Architecture-Preview.html to clean visual PNG files in Learning/Images/ (zero raw Mermaid code)."""
    saved: list[Path] = []
    flow_png = images_dir / "Screen-Flow.png"
    uml_png = images_dir / "Architecture-UML.png"
    overview_png = images_dir / "Architecture-Overview.png"

    if importlib.util.find_spec("playwright") is not None:
        try:
            from playwright.sync_api import sync_playwright

            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True)
                page = browser.new_page(viewport={"width": 1440, "height": 960}, device_scale_factor=2)
                page.goto(html_path.resolve().as_uri(), wait_until="networkidle")

                for selector, out_path in (
                    ('[data-guide-block="architecture-overview"]', overview_png),
                    ('[data-guide-block="screen-flow"]', flow_png),
                    ('[data-guide-block="uml-diagram"]', uml_png),
                ):
                    loc = page.locator(selector)
                    if loc.count() == 1:
                        loc.screenshot(path=str(out_path))
                        saved.append(out_path)

                browser.close()
                if flow_png.is_file() and uml_png.is_file():
                    return saved
        except Exception as exc:
            print(f"[INFO] Playwright diagram snapshot fallback ({exc}); trying browser CLI...")

    # Fallback: use system Chrome / Edge headless --screenshot if Playwright is not installed
    chrome_candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/usr/bin/google-chrome",
        "/usr/bin/chromium-browser",
        "/usr/bin/chromium",
    ]
    chrome_bin = next((c for c in chrome_candidates if os.path.exists(c)), None)
    if chrome_bin:
        for target_png in (flow_png, uml_png):
            subprocess.run(
                [
                    chrome_bin,
                    "--headless=new",
                    "--disable-gpu",
                    "--window-size=1100,900",
                    f"--screenshot={target_png}",
                    html_path.resolve().as_uri(),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            if target_png.is_file() and target_png.stat().st_size > 0:
                saved.append(target_png)

    return saved


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate UML and Screen Flow diagrams, visual PNGs, and prompts for a MAUI project.")
    parser.add_argument("--project-root", default=str(Path(__file__).resolve().parent.parent), help="Project root path")
    args = parser.parse_args()

    project_root = Path(args.project_root).resolve()
    diagrams_dir = project_root / "Learning/Diagrams"
    images_dir = project_root / "Learning/Images"
    diagrams_dir.mkdir(parents=True, exist_ok=True)
    images_dir.mkdir(parents=True, exist_ok=True)

    classes = scan_classes(project_root)
    screens, edges = scan_screen_flow(project_root)

    uml_mmd = build_uml_mermaid(classes)
    flow_mmd = build_screen_flow_mermaid(screens, edges)
    visual_overview = build_visual_overview_html(classes, screens)
    visual_flow = build_visual_flow_html(screens, edges, classes)
    visual_uml = build_visual_uml_html(classes)

    uml_path = diagrams_dir / "Architecture-UML.mmd"
    flow_path = diagrams_dir / "Screen-Flow.mmd"
    prompts_path = diagrams_dir / "Architecture-Diagram-Prompts.md"
    html_path = diagrams_dir / "Architecture-Preview.html"

    uml_path.write_text(uml_mmd, encoding="utf-8")
    flow_path.write_text(flow_mmd, encoding="utf-8")

    html_content = f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
  <meta charset="UTF-8">
  <title>תרשימי ארכיטקטורה — תיק פרויקט .NET MAUI</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ font-family: 'Segoe UI', Tahoma, sans-serif; background: #f8fafc; color: #0f172a; margin: 20px; }}
    .card {{ width: 1360px; max-width: 100%; background: #ffffff; border: 2px solid #cbd5e1; border-radius: 14px; padding: 20px 24px; margin: 0 auto 24px auto; box-shadow: 0 4px 10px rgba(15,23,42,0.05); }}
    h2 {{ color: #0c4a6e; margin: 0 0 14px 0; font-size: 19px; }}
    .diagram-visual {{ background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 14px; }}
    /* Overview 4-layer + Side column */
    .ov-layout {{ display: grid; grid-template-columns: 1fr 240px; gap: 16px; align-items: stretch; }}
    .ov-main {{ display: flex; flex-direction: column; gap: 8px; }}
    .ov-layer {{ border-radius: 10px; padding: 12px 14px; border: 2px solid; }}
    .ov-views {{ background: #eef2ff; border-color: #6366f1; }}
    .ov-viewmodels {{ background: #f5f3ff; border-color: #8b5cf6; }}
    .ov-services {{ background: #f0fdfa; border-color: #14b8a6; }}
    .ov-models {{ background: #eff6ff; border-color: #3b82f6; }}
    .ov-layer-head {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }}
    .ov-tag {{ font-weight: 800; font-size: 13.5px; color: #0f172a; }}
    .ov-sub {{ font-size: 11.5px; color: #475569; font-family: Consolas, monospace; direction: ltr; unicode-bidi: isolate; }}
    .ov-pills {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    .ov-pill {{ font-family: Consolas, monospace; font-size: 11.5px; font-weight: 600; padding: 3px 9px; border-radius: 999px; background: #ffffff; border: 1px solid #cbd5e1; color: #1e293b; direction: ltr; unicode-bidi: isolate; }}
    .ov-side {{ display: flex; flex-direction: column; gap: 12px; }}
    .ov-side-box {{ flex: 1; border-radius: 10px; padding: 14px; border: 2px dashed; display: flex; flex-direction: column; justify-content: center; }}
    .ov-di {{ background: #f8fafc; border-color: #475569; }}
    .ov-tests {{ background: #fefce8; border-color: #ca8a04; }}
    .ov-side-title {{ font-weight: 800; font-size: 13.5px; color: #0f172a; margin-bottom: 6px; direction: ltr; unicode-bidi: isolate; }}
    .ov-side-body {{ font-family: Consolas, monospace; font-size: 11.5px; color: #334155; line-height: 1.55; direction: ltr; unicode-bidi: isolate; }}
    /* Flow bands */
    .flow-band {{ text-align: center; padding: 3px 8px; }}
    .flow-band-text {{ display: inline-block; background: #f1f5f9; border: 1px solid #cbd5e1; border-radius: 999px; padding: 2px 12px; font-size: 11.5px; font-weight: 700; color: #334155; direction: ltr; unicode-bidi: isolate; }}
    /* Screen flow routes row */
    .nav-edges-row {{ margin-top: 12px; padding-top: 10px; border-top: 1px dashed #cbd5e1; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
    .nav-row-title {{ font-weight: 700; font-size: 12px; color: #334155; }}
    .nav-pill {{ background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 6px; padding: 3px 9px; font-size: 11.5px; color: #1e293b; direction: ltr; unicode-bidi: isolate; }}
    /* 4 Horizontal UML Swimlanes */
    .swimlane {{ border-radius: 10px; padding: 10px 12px; border: 2px solid; margin-bottom: 4px; }}
    .lane-views {{ background: #eef2ff; border-color: #6366f1; }}
    .lane-vm {{ background: #f5f3ff; border-color: #8b5cf6; }}
    .lane-svc {{ background: #f0fdfa; border-color: #14b8a6; }}
    .lane-mod {{ background: #eff6ff; border-color: #3b82f6; }}
    .swimlane-label {{ font-size: 12px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.4px; color: #1e293b; margin-bottom: 8px; direction: ltr; unicode-bidi: isolate; }}
    .swimlane-cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 10px; }}
    .uml-card {{ background: #ffffff; border: 2px solid #94a3b8; border-radius: 8px; overflow: hidden; }}
    .card-views {{ border-color: #4f46e5; }}
    .card-views .uml-header {{ background: #e0e7ff; color: #312e81; }}
    .card-viewmodels {{ border-color: #7c3aed; }}
    .card-viewmodels .uml-header {{ background: #ede9fe; color: #4c1d95; }}
    .card-services {{ border-color: #0d9488; }}
    .card-services .uml-header {{ background: #ccfbf1; color: #134e4a; }}
    .card-models {{ border-color: #2563eb; }}
    .card-models .uml-header {{ background: #dbeafe; color: #1e3a8a; }}
    .card-dto {{ border-color: #d97706; }}
    .card-dto .uml-header {{ background: #fef3c7; color: #78350f; }}
    .uml-header {{ padding: 6px 10px; border-bottom: 1px solid rgba(15,23,42,0.12); }}
    .uml-title {{ font-size: 12.5px; font-weight: 800; font-family: Consolas, monospace; }}
    .uml-section {{ padding: 6px 10px; border-bottom: 1px solid #e2e8f0; font-family: Consolas, monospace; font-size: 11px; color: #1e293b; }}
    .uml-section:last-child {{ border-bottom: none; }}
    .uml-member {{ margin: 2px 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
    .uml-empty {{ color: #94a3b8; font-style: italic; font-size: 10.5px; }}
    .uml-legend {{ margin-top: 12px; padding-top: 10px; border-top: 1px dashed #cbd5e1; display: flex; flex-wrap: wrap; gap: 12px; align-items: center; font-size: 11.5px; color: #334155; }}
    .leg-item {{ display: inline-flex; align-items: center; gap: 5px; font-weight: 600; }}
    .leg-dot {{ width: 10px; height: 10px; border-radius: 3px; display: inline-block; }}
    .dot-views {{ background: #4f46e5; }}
    .dot-vm {{ background: #7c3aed; }}
    .dot-svc {{ background: #0d9488; }}
    .dot-mod {{ background: #2563eb; }}
    .dot-dto {{ background: #d97706; }}
    .leg-sep {{ color: #cbd5e1; }}
    .leg-rel {{ font-family: Consolas, monospace; background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 5px; padding: 2px 7px; direction: ltr; unicode-bidi: isolate; }}
  </style>
</head>
<body>
  <main data-guide-overview>
    <section class="card" data-guide-block="architecture-overview">
      <h2>1. מבט-על על הארכיטקטורה (Architecture Overview)</h2>
      {visual_overview}
    </section>
    <section class="card" data-guide-block="screen-flow">
      <h2>2. תרשים זרימת מסכים (Screen Flow Diagram)</h2>
      {visual_flow}
    </section>
    <section class="card" data-guide-block="uml-diagram">
      <h2>3. תרשים מחלקות לפי שכבות (UML Swimlanes)</h2>
      {visual_uml}
    </section>
  </main>
</body>
</html>
"""
    html_path.write_text(html_content, encoding="utf-8")

    captured_pngs = capture_diagram_images(html_path, images_dir)

    flow_img_md = "\n![תרשים זרימת מסכים (Screen Flow)](../Images/Screen-Flow.png)\n" if (images_dir / "Screen-Flow.png").is_file() else ""
    uml_img_md = "\n![תרשים מחלקות (UML Class Diagram)](../Images/Architecture-UML.png)\n" if (images_dir / "Architecture-UML.png").is_file() else ""

    prompts_md = f"""# תרשימי ארכיטקטורה ופרומפטים לתיק הפרויקט (883589)

קובץ זה נוצר אוטומטית מתוך קוד הפרויקט על ידי `Generate-Architecture-Diagrams.py`.
הוא מכיל את **תרשים זרימת המסכים (Screen Flow Diagram)** ואת **תרשים המחלקות (UML Class Diagram)** — כולל **תמונות PNG ויזואליות מוכנות** (`Learning/Images/Screen-Flow.png` ו-`Learning/Images/Architecture-UML.png`) — לשילוב בפרק **"מבנה / ארכיטקטורה של הפרויקט"** בתיק הפרויקט ובספר הלמידה (`MAUI-Learning-Book.pdf`).

---

## 1. תרשים זרימת מסכים (Screen Flow Diagram)
{flow_img_md}
```mermaid
{flow_mmd.strip()}
```

### פרומפט שמור ליצירת תרשים זרימת המסכים בעיצוב גרפי:
> צור תרשים זרימת מסכים (Screen Flow Diagram) נקי וברור עבור אפליקציית .NET MAUI. מסך הפתיחה וההיררכיה הראשיים מנוהלים ב-`AppShell`, והמסכים בפרויקט הם: `{', '.join(screens)}`. הצג חיצים ברורים למעברי הניווט (`Shell.Current.GoToAsync`) בין המסכים לפי מבנה ה-Mermaid שלעיל.

---

## 2. תרשים מחלקות (UML Class Diagram)
{uml_img_md}
```mermaid
{uml_mmd.strip()}
```

### פרומפט שמור ליצירת תרשים ה-UML בעיצוב גרפי:
> צור תרשים מחלקות UML תקני (UML Class Diagram) המחולק לשכבות MVVM (`Models`, `Services`, `ViewModels`, `Views`) עבור פרויקט ה-.NET MAUI, כולל קשרי ירושה (`<|--`), הכלה, והזרקת תלויות בבנאי (`..> DI`), בהתבסס על הגדרת ה-Mermaid שלעיל.
"""
    prompts_path.write_text(prompts_md, encoding="utf-8")

    print(f"Generated Screen Flow Diagram: {flow_path}")
    print(f"Generated UML Class Diagram:   {uml_path}")
    print(f"Generated Saved Prompts:       {prompts_path}")
    print(f"Generated HTML Preview:        {html_path}")
    for png in captured_pngs:
        print(f"Generated Visual PNG Image:    {png}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
