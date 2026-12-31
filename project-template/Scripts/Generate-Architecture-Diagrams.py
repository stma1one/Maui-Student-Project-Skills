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
        r"\b(?:public|protected)\s+(?:virtual\s+|override\s+|static\s+|required\s+)?([A-Za-z0-9_<>,\.\?\[\]]+)\s+([A-Za-z_][A-Za-z0-9_]*)\s*(?:\{\s*get;|=>)"
    )
    iface_prop_re = re.compile(
        r"(?m)^\s*([A-Za-z0-9_<>,\.\?\[\]]+)\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{\s*get;"
    )
    method_re = re.compile(
        r"\b(public|protected)\s+(?:async\s+|virtual\s+|override\s+|static\s+|abstract\s+)*([A-Za-z0-9_<>,\.\?\[\]]+)\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(([^)]*)\)"
    )
    iface_method_re = re.compile(
        r"(?m)^\s*(?:Task(?:<[^>]+>)?|ValueTask(?:<[^>]+>)?|void|bool|int|double|string\??|List<[^>]+>|IReadOnlyList<[^>]+>|IEnumerable<[^>]+>|[A-Z][A-Za-z0-9_<>,\.\?\[\]]*)\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(([^)]*)\)\s*;"
    )
    field_re = re.compile(
        r"\bprivate\s+(?:readonly\s+)?([A-Za-z0-9_<>,\.\?\[\]]+)\s+(_[A-Za-z0-9_]+)\s*;"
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
            if name in {"App", "Resource"}:
                continue
            bases = []
            if base_list:
                bases = [b.strip().split("<")[0].split(".")[-1] for b in base_list.split(",") if b.strip()]

            props: list[tuple[str, str]] = []
            seen_props: set[str] = set()
            for pm in prop_re.finditer(text):
                ptype, pname = pm.groups()
                if pname not in seen_props and ptype not in {"return", "new", "var", "class", "interface"}:
                    seen_props.add(pname)
                    props.append((pname, ptype))
            if kind == "interface":
                for pm in iface_prop_re.finditer(text):
                    ptype, pname = pm.groups()
                    if pname not in seen_props and ptype not in {"return", "using", "namespace", "public", "private"}:
                        seen_props.add(pname)
                        props.append((pname, ptype))
            if not props:
                for fm in field_re.finditer(text):
                    ftype, fname = fm.groups()
                    if fname not in seen_props:
                        seen_props.add(fname)
                        props.append((fname, ftype))

            methods: list[tuple[str, str]] = []
            seen_methods: set[str] = set()
            deps: list[str] = []
            for mm in method_re.finditer(text):
                vis, ret_type, mname, params = mm.groups()
                if mname == name:
                    for param in params.split(","):
                        parts = param.strip().split()
                        if len(parts) >= 2:
                            dep_type = parts[0].split(".")[-1]
                            if dep_type not in deps:
                                deps.append(dep_type)
                    continue
                if mname not in seen_methods and ret_type not in {"return", "if", "while", "for", "foreach", "switch", "catch"}:
                    seen_methods.add(mname)
                    prefix = "#" if vis == "protected" else "+"
                    methods.append((f"{prefix} {mname}", ret_type))

            if kind == "interface":
                for im in iface_method_re.finditer(text):
                    full_line = im.group(0).strip()
                    mname = im.group(1)
                    ret_type = full_line.split(mname, 1)[0].strip()
                    if mname not in seen_methods and ret_type not in {"return", "using", "namespace"}:
                        seen_methods.add(mname)
                        methods.append((f"+ {mname}", ret_type))

            # Also check constructor injections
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


def scan_erd_entities(project_root: Path) -> list[dict[str, object]]:
    """Scan C# model files for SQLite / SQLiteNetExtensions ERD entities, keys, and relationships."""
    entities: list[dict[str, object]] = []
    cs_files = [
        p for p in sorted(project_root.rglob("*.cs"))
        if "/bin/" not in p.as_posix()
        and "/obj/" not in p.as_posix()
        and "/Scripts/" not in p.as_posix()
        and "/Platforms/" not in p.as_posix()
        and not is_test_source(p, project_root)
    ]

    entity_marker_re = re.compile(r"\[(?:Table|PrimaryKey|ForeignKey|OneToMany|ManyToOne|ManyToMany|OneToOne)\b")
    class_re = re.compile(r"(?:\[Table\(\"([^\"]+)\"\)\]\s*)?\bpublic\s+(?:(?:partial|sealed|abstract)\s+)*class\s+([A-Za-z_][A-Za-z0-9_]*)")
    prop_with_attrs_re = re.compile(
        r"((?:\s*\[[^\]]+\]\s*)*)\s*public\s+(?:virtual\s+)?([A-Za-z0-9_<>,\.\?\[\]]+)\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{\s*get;",
        re.MULTILINE,
    )

    for cs_file in cs_files:
        text = strip_comments(cs_file.read_text(encoding="utf-8", errors="ignore"))
        if not entity_marker_re.search(text):
            continue
        cm = class_re.search(text)
        if not cm:
            continue
        table_name = cm.group(1) or cm.group(2)
        class_name = cm.group(2)
        columns: list[dict[str, str]] = []
        navs: list[dict[str, str]] = []
        one_to_one_targets: set[str] = set()
        fk_count = 0

        for pm in prop_with_attrs_re.finditer(text):
            attrs, ptype, pname = pm.groups()
            attrs_str = attrs or ""
            if re.search(r"\[OneToMany\b", attrs_str):
                navs.append({"kind": "1:N", "name": pname, "attr": "[OneToMany]", "target": re.sub(r".*<([^>]+)>", r"\1", ptype)})
                continue
            if re.search(r"\[ManyToOne\b", attrs_str):
                navs.append({"kind": "N:1", "name": pname, "attr": "[ManyToOne]", "target": ptype.rstrip("?")})
                continue
            if re.search(r"\[ManyToMany\b", attrs_str):
                navs.append({"kind": "M:N", "name": pname, "attr": "[ManyToMany]", "target": re.sub(r".*<([^>]+)>", r"\1", ptype)})
                continue
            if re.search(r"\[OneToOne\b", attrs_str):
                target_name = ptype.rstrip("?")
                one_to_one_targets.add(target_name)
                navs.append({"kind": "1:1", "name": pname, "attr": "[OneToOne]", "target": target_name})
                continue

            fk_match = re.search(r"\[ForeignKey\(typeof\(([A-Za-z_][A-Za-z0-9_]*)\)\)\]", attrs_str)
            if re.search(r"\[PrimaryKey\b", attrs_str):
                badge = "PK"
                extra = f"{ptype}, AutoInc" if re.search(r"\[AutoIncrement\b", attrs_str) else ptype
                columns.append({"badge": badge, "name": pname, "detail": extra, "ctype": ptype})
            elif fk_match:
                badge = "FK"
                fk_count += 1
                fk_target = fk_match.group(1)
                extra = f"-> {fk_target}.Id"
                columns.append({"badge": badge, "name": pname, "detail": extra, "ctype": ptype, "fk_target": fk_target})
            elif re.search(r"\[Unique\b", attrs_str):
                badge = "UQ"
                extra = f"Unique ({ptype})"
                columns.append({"badge": badge, "name": pname, "detail": extra, "ctype": ptype})
            elif re.search(r"\[NotNull\b", attrs_str):
                badge = "NN"
                extra = ptype
                columns.append({"badge": badge, "name": pname, "detail": extra, "ctype": ptype})
            else:
                badge = "COL"
                extra = ptype
                columns.append({"badge": badge, "name": pname, "detail": extra, "ctype": ptype})

        for col in columns:
            if col["badge"] == "FK":
                target_cls = col.get("fk_target", "")
                col["card"] = "1:1" if target_cls in one_to_one_targets else "1:N"

        # Always keep PK and FK columns even when a table has more than 10 columns
        if len(columns) > 10:
            key_indices = {i for i, c in enumerate(columns) if c["badge"] in {"PK", "FK"}}
            kept_indices = set(key_indices)
            for i in range(len(columns)):
                if len(kept_indices) >= 10:
                    break
                kept_indices.add(i)
            columns = [c for i, c in enumerate(columns) if i in kept_indices]

        if columns or navs:
            entities.append(
                {
                    "table": table_name,
                    "class_name": class_name,
                    "is_junction": fk_count >= 2,
                    "columns": columns,
                    "navs": navs[:5],
                }
            )

    return entities


def build_erd_mermaid(entities: list[dict[str, object]]) -> str:
    """Build a Mermaid erDiagram source file from scanned SQLite entities."""
    lines = ["erDiagram"]
    entity_names = {str(e["class_name"]): str(e["table"]) for e in entities}
    for e in entities:
        tname = str(e["table"])
        lines.append(f"    {tname} {{")
        for col in e.get("columns", []):
            badge = col["badge"]
            ctype = str(col.get("ctype") or col["detail"].split(",")[0].split("->")[0].strip()).replace("?", "") or "string"
            if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", ctype):
                ctype = "int" if badge in {"PK", "FK"} else "string"
            key_tok = " PK" if badge == "PK" else (" FK" if badge == "FK" else "")
            lines.append(f"        {ctype} {col['name']}{key_tok}")
        lines.append("    }")
    seen_edges: set[tuple[str, str, str]] = set()
    for e in entities:
        src_table = str(e["table"])
        for col in e.get("columns", []):
            if col["badge"] == "FK" and "->" in col["detail"]:
                target_cls = col["detail"].split("->")[1].strip().split(".")[0]
                target_table = entity_names.get(target_cls, target_cls)
                edge = (target_table, src_table, col["name"])
                if edge not in seen_edges:
                    seen_edges.add(edge)
                    lines.append(f'    {target_table} ||--o{{ {src_table} : "{col["name"]} (1:N)"')
    return "\n".join(lines) + "\n"


def build_visual_erd_html(entities: list[dict[str, object]]) -> str:
    """Build a publication-grade visual ERD diagram with automatic SVG Crow's-Foot connectors."""
    palette = [
        ("erd-blue", "צד ה-N / ישות מקושרת"),
        ("erd-teal", "צד ה-1 / ישות ראשית"),
        ("erd-purple", "ישות (M:N)"),
        ("erd-indigo", "ישות נתונים"),
    ]
    fk_targets = {
        str(col.get("fk_target", ""))
        for e in entities
        for col in e.get("columns", [])
        if col.get("badge") == "FK" and col.get("fk_target")
    }
    cards: list[str] = []
    rel_badges: list[str] = []
    color_idx = 0
    for e in entities:
        tname = html.escape(str(e["table"]))
        cname = html.escape(str(e["class_name"]))
        is_parent = str(e["class_name"]) in fk_targets
        has_fk = any(col.get("badge") == "FK" for col in e.get("columns", []))
        if e.get("is_junction"):
            cls = "erd-amber"
            role_label = "טבלת גישור (Junction)"
        elif is_parent and not has_fk:
            cls = "erd-teal"
            role_label = "צד ה-1 (יחיד)"
        elif has_fk:
            cls = "erd-blue"
            role_label = "צד ה-N (רבים)"
        else:
            cls, role_label = palette[color_idx % len(palette)]
            color_idx += 1

        col_rows = []
        for col in e.get("columns", []):
            b = html.escape(str(col["badge"]))
            b_cls = f"badge-{b.lower()}"
            row_cls = "erd-row"
            data_attrs = ""
            if col["badge"] == "PK":
                row_cls = "erd-row row-hi-pk"
                data_attrs = ' data-erd-pk="true"'
            elif col["badge"] == "FK" and col.get("fk_target"):
                target_raw = str(col["fk_target"])
                card_raw = str(col.get("card", "1:N"))
                row_cls = "erd-row row-hi-fk"
                data_attrs = (
                    f' data-erd-fk-target="{html.escape(target_raw)}"'
                    f' data-erd-fk-col="{html.escape(str(col["name"]))}"'
                    f' data-erd-fk-card="{html.escape(card_raw)}"'
                )
            col_rows.append(
                f'<div class="{row_cls}" dir="ltr"{data_attrs}>'
                f'<span class="erd-badge {b_cls}">{b}</span>'
                f'<span class="erd-col-name">{html.escape(str(col["name"]))}</span>'
                f'<span class="erd-col-type">{html.escape(str(col["detail"]))}</span>'
                f'</div>'
            )
            if col["badge"] == "FK" and "->" in str(col["detail"]):
                target = str(col["detail"]).split("->")[1].strip().split(".")[0]
                card_label = str(col.get("card", "1:N")).replace(":", " : ")
                rel_badges.append(
                    f'<span class="erd-rel-pill" dir="ltr"><strong>{html.escape(target)}</strong> {html.escape(card_label)} <strong>{tname}</strong> ({html.escape(str(col["name"]))} FK)</span>'
                )

        nav_rows = []
        for nav in e.get("navs", []):
            nav_rows.append(
                f'<div class="erd-row" dir="ltr">'
                f'<span class="erd-badge badge-nav">{html.escape(str(nav["kind"]))}</span>'
                f'<span class="erd-col-name">{html.escape(str(nav["name"]))}</span>'
                f'<span class="erd-col-type">{html.escape(str(nav["attr"]))}</span>'
                f'</div>'
            )
        nav_block = (
            f'<div class="erd-nav-head" dir="ltr">Navigation (SQLiteNetExtensions)</div>{"".join(nav_rows)}'
            if nav_rows else ""
        )

        cards.append(
            f'<div class="erd-card {cls}" data-erd-entity="{cname}" data-erd-table="{tname}">'
            f'<div class="erd-header"><span class="erd-title" dir="ltr">{tname}</span><span class="erd-role">{role_label}</span></div>'
            f'<div class="erd-body">{"".join(col_rows)}{nav_block}</div>'
            f'</div>'
        )

    n_entities = len(entities)
    if n_entities <= 1:
        grid_cls = "erd-cards erd-cards-1"
    elif n_entities == 2:
        grid_cls = "erd-cards erd-cards-2"
    else:
        grid_cls = "erd-cards erd-cards-n"

    crows_legend = (
        '<div class="erd-crows-legend">'
        '<div><strong>סימון Crow&#39;s Foot:</strong> '
        '<span class="erd-sym-pill" dir="ltr">||</span> בדיוק אחד (חובה) &nbsp;&nbsp; '
        '<span class="erd-sym-pill" dir="ltr">o&lt;</span> אפס או רבים</div>'
        + (f'<div class="erd-fk-pills">{"".join(rel_badges)}</div>' if rel_badges else "")
        + '</div>'
    )
    notes = (
        '<div class="erd-notes">'
        '<div class="erd-note"><strong>כלל הזהב בקשר 1:N</strong><div>המפתח הזר (<code dir="ltr">FK</code>) וה-<code dir="ltr">[ManyToOne]</code> נמצאים בצד ה-N; הרשימה עם <code dir="ltr">[OneToMany]</code> נמצאת בצד ה-1.</div></div>'
        '<div class="erd-note"><strong>טבלת גישור (Junction) בקשר M:N</strong><div>שוברת קשר רבים-לרבים לשני קשרי 1:N ומחזיקה שני מפתחות זרים ומידע ייחודי לקשר.</div></div>'
        '<div class="erd-note"><strong>CascadeOperation</strong><div>קובע מה קורה לישויות ילדים בעת קריאה/שמירה/מחיקה (<code dir="ltr">CascadeRead</code>, <code dir="ltr">CascadeInsert</code>, <code dir="ltr">CascadeDelete</code>).</div></div>'
        '</div>'
    )
    return (
        '<div class="diagram-visual">'
        '<div class="erd-stage">'
        f'<div class="{grid_cls}">{"".join(cards)}</div>'
        '<svg class="erd-svg-overlay" xmlns="http://www.w3.org/2000/svg"></svg>'
        '</div>'
        f'{crows_legend}{notes}</div>'
    )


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
            m_type = str(ptype).replace("<", "~").replace(">", "~")
            lines.append(f"    +{m_type} {pname}")
        for mname, rtype in c["methods"]:
            clean_m = str(mname).lstrip("+#- ").strip()
            m_ret = str(rtype).replace("<", "~").replace(">", "~")
            lines.append(f"    +{clean_m}() {m_ret}")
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
    """Build a dedicated wide SVG tree Screen Flow diagram from AppShell to enriched color-coded screen cards."""
    vm_map = {str(c["name"]): c for c in classes if classify_swimlane(c) == "viewmodels"}
    svc_names = [str(c["name"]) for c in classes if classify_swimlane(c) == "services"][:5]
    display_screens = [s for s in screens if s != "AppShell"] or ["MainPage"]
    display_screens = display_screens[:6]

    card_w = 210
    gap = 18
    total_w = max(960, len(display_screens) * (card_w + gap) + 40)
    svg_h = 118
    root_x = total_w // 2
    root_y = 36

    palette = [
        ("#eff6ff", "#2563eb", "#1e40af"),
        ("#f0fdfa", "#0d9488", "#115e59"),
        ("#f5f3ff", "#7c3aed", "#5b21b6"),
        ("#fffbeb", "#d97706", "#92400e"),
        ("#fdf2f8", "#db2777", "#9d174d"),
        ("#eef2ff", "#4f46e5", "#3730a3"),
    ]

    svg_lines: list[str] = []
    cards_html: list[str] = []
    start_x = (total_w - (len(display_screens) * card_w + (len(display_screens) - 1) * gap)) // 2

    for idx, scr in enumerate(display_screens):
        cx = start_x + idx * (card_w + gap) + card_w // 2
        bg, border, fg = palette[idx % len(palette)]
        guess_vm = scr.replace("Page", "ViewModel") if scr.endswith("Page") else f"{scr}ViewModel"
        vm_obj = vm_map.get(guess_vm)
        vm_label = guess_vm if vm_obj else "(BindingContext)"
        bullets: list[str] = []
        if vm_obj:
            for pname, _ in list(vm_obj.get("props", []))[:2]:
                bullets.append(f"<li><code>{html.escape(str(pname))}</code></li>")
            for mname, _ in list(vm_obj.get("methods", []))[:2]:
                clean_m = str(mname).lstrip("+#- ").strip()
                bullets.append(f"<li><code>{html.escape(clean_m)}()</code></li>")
        if not bullets:
            bullets.append("<li>אינטראקציית משתמש ו-Data Binding</li>")

        svg_lines.append(
            f'<path d="M {root_x} {root_y + 22} L {root_x} 76 L {cx} 76 L {cx} 110" '
            f'fill="none" stroke="{border}" stroke-width="2.5" marker-end="url(#arrowHead)" />'
        )
        cards_html.append(
            f'<div class="sf-card" style="border-color:{border};">'
            f'<div class="sf-card-head" style="background:{border};"><div class="sf-card-title" dir="ltr">{html.escape(scr)}</div></div>'
            f'<div class="sf-card-body">'
            f'<div class="sf-vm-pill" dir="ltr">{html.escape(vm_label)}</div>'
            f'<ul class="sf-bullets">{"".join(bullets[:3])}</ul>'
            f'</div></div>'
        )

    svg = (
        f'<svg viewBox="0 0 {total_w} {svg_h}" width="100%" style="max-width:1320px;display:block;margin:0 auto;" xmlns="http://www.w3.org/2000/svg">'
        f'<defs><marker id="arrowHead" markerWidth="10" markerHeight="7" refX="9" refY="3.5" orient="auto">'
        f'<polygon points="0 0, 10 3.5, 0 7" fill="#475569"/></marker></defs>'
        f'{"".join(svg_lines)}'
        f'<rect x="{root_x - 140}" y="{root_y - 22}" width="280" height="44" rx="12" fill="#0369a1"/>'
        f'<text x="{root_x}" y="{root_y + 5}" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="14.5" font-weight="700" fill="#ffffff">AppShell — נקודת פתיחה וניווט ראשי</text>'
        f'</svg>'
    )
    shared_strip = (
        f'<div class="sf-shared-strip">כל המסכים חולקים שירותים מוזרקים דרך <code>MauiProgram</code> (DI): '
        f'<span dir="ltr">{", ".join(html.escape(s) for s in svc_names)}</span></div>'
        if svc_names else ""
    )
    return f'<div class="diagram-visual">{svg}<div class="sf-cards-grid">{"".join(cards_html)}</div>{shared_strip}</div>'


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
            f'<div class="uml-member{" cmd" if "command" in pname.lower() else ""}">+ {html.escape(ptype)} <strong>{html.escape(pname)}</strong></div>'
            for pname, ptype in props_list
        )
        methods_html = "".join(
            f'<div class="uml-member mth">{html.escape(mname)}() : {html.escape(rtype)}</div>'
            for mname, rtype in methods_list
        )
        bases_list = [str(b) for b in c.get("bases", []) if str(b)]
        base_tag_html = f'<div class="uml-member tag">: {html.escape(", ".join(bases_list[:2]))}</div>' if bases_list else ""
        badge_map = {"views": "View", "viewmodels": "VM", "services": "Service", "models": "Model"}
        role_badge = "&lt;&lt;Interface&gt;&gt;" if c.get("kind") == "interface" else ("DTO" if is_dto else ("Shell" if cname.lower() == "appshell" else ("Base" if cname.lower().startswith("base") else badge_map.get(lane_key, ""))))
        if cname.lower().startswith("base") and lane_key == "viewmodels":
            card_cls = "uml-card card-base"
        elif c.get("kind") == "interface" and lane_key == "services":
            card_cls = "uml-card card-iface"
        sections = ""
        if base_tag_html or props_html:
            sections += f'<div class="uml-section">{base_tag_html}{props_html}</div>'
        if methods_html:
            sections += f'<div class="uml-section">{methods_html}</div>'
        if not sections:
            sections = '<div class="uml-section"><div class="uml-empty">(XAML / structural type)</div></div>'
        return (
            f'<div class="{card_cls}" dir="ltr">'
            f'<div class="uml-header"><div class="uml-title">{html.escape(cname)}</div><span class="uml-role-tag">{role_badge}</span></div>'
            f'{sections}'
            f'</div>'
        )

    swimlane_blocks: list[str] = []
    for lane_key, lane_title, lane_css, next_flow in lane_specs:
        lane_items = lanes[lane_key]
        if not lane_items:
            continue
        if lane_key == "models":
            model_items = [c for c in lane_items if not any(k in str(c["name"]).lower() for k in ("dto", "request", "response", "summary", "count", "item"))]
            dto_items = [c for c in lane_items if c not in model_items]
            if model_items and dto_items:
                m_html = "".join(render_card(c, lane_key) for c in model_items[:5])
                d_html = "".join(render_card(c, lane_key) for c in dto_items[:4])
                lane_body = (
                    f'<div class="grid-data">'
                    f'<div class="sub-box"><div class="sub-hdr">Domain Models</div><div class="swimlane-cards">{m_html}</div></div>'
                    f'<div class="sub-box dto-box"><div class="sub-hdr">Query / Transfer DTOs</div><div class="swimlane-cards">{d_html}</div></div>'
                    f'</div>'
                )
            else:
                lane_body = f'<div class="swimlane-cards">{"".join(render_card(c, lane_key) for c in lane_items[:6])}</div>'
        else:
            lane_body = f'<div class="swimlane-cards">{"".join(render_card(c, lane_key) for c in lane_items[:6])}</div>'
        swimlane_blocks.append(
            f'<div class="swimlane {lane_css}">'
            f'<div class="swimlane-label" dir="ltr">{lane_title}</div>'
            f'{lane_body}'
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
    erd_png = images_dir / "Architecture-ERD.png"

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
                    ('[data-guide-block="erd-diagram"]', erd_png),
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
    erd_entities = scan_erd_entities(project_root)

    uml_mmd = build_uml_mermaid(classes)
    flow_mmd = build_screen_flow_mermaid(screens, edges)
    visual_overview = build_visual_overview_html(classes, screens)
    visual_flow = build_visual_flow_html(screens, edges, classes)
    visual_uml = build_visual_uml_html(classes)

    uml_path = diagrams_dir / "Architecture-UML.mmd"
    flow_path = diagrams_dir / "Screen-Flow.mmd"
    erd_path = diagrams_dir / "Architecture-ERD.mmd"
    prompts_path = diagrams_dir / "Architecture-Diagram-Prompts.md"
    html_path = diagrams_dir / "Architecture-Preview.html"

    uml_path.write_text(uml_mmd, encoding="utf-8")
    flow_path.write_text(flow_mmd, encoding="utf-8")

    erd_section_html = ""
    erd_mmd = ""
    if erd_entities:
        erd_mmd = build_erd_mermaid(erd_entities)
        erd_path.write_text(erd_mmd, encoding="utf-8")
        visual_erd = build_visual_erd_html(erd_entities)
        erd_section_html = (
            '\n    <section class="card" data-guide-block="erd-diagram">\n'
            '      <h2>4. תרשים קשרי ישויות (Entity-Relationship Diagram — ERD)</h2>\n'
            f'      {visual_erd}\n'
            '    </section>'
        )

    erd_script = r"""<script>
(function () {
  var SVG_NS = "http://www.w3.org/2000/svg";
  function el(tag, attrs, text) {
    var node = document.createElementNS(SVG_NS, tag);
    Object.keys(attrs || {}).forEach(function (k) { node.setAttribute(k, String(attrs[k])); });
    if (text !== undefined) node.textContent = text;
    return node;
  }
  function drawOneMarker(svg, x, y, dir, color, label) {
    // dir = +1 means line goes right away from target card; -1 means line goes left away from target card
    var x1 = x + dir * 10;
    var x2 = x + dir * 20;
    svg.appendChild(el("line", { x1: x1, y1: y - 11, x2: x1, y2: y + 11, stroke: color, "stroke-width": 3, "stroke-linecap": "round" }));
    svg.appendChild(el("line", { x1: x2, y1: y - 11, x2: x2, y2: y + 11, stroke: color, "stroke-width": 3, "stroke-linecap": "round" }));
    var tx = x + dir * 15;
    svg.appendChild(el("text", { x: tx, y: y - 17, "text-anchor": "middle", "font-size": 12.5, "font-weight": 800, fill: color, direction: "ltr", "font-family": "Consolas, monospace" }, label || "1"));
  }
  function drawZeroManyMarker(svg, x, y, dir, color) {
    // Crow's foot touching the FK card edge at x, fanning back into corridor by dir
    var prongX = x + dir * 22;
    var circleX = x + dir * 32;
    svg.appendChild(el("line", { x1: x, y1: y, x2: prongX, y2: y - 12, stroke: color, "stroke-width": 2.8, "stroke-linecap": "round" }));
    svg.appendChild(el("line", { x1: x, y1: y, x2: prongX, y2: y + 12, stroke: color, "stroke-width": 2.8, "stroke-linecap": "round" }));
    svg.appendChild(el("line", { x1: x, y1: y, x2: circleX, y2: y, stroke: color, "stroke-width": 2.8, "stroke-linecap": "round" }));
    svg.appendChild(el("circle", { cx: circleX, cy: y, r: 5.5, fill: "#ffffff", stroke: color, "stroke-width": 2.6 }));
    svg.appendChild(el("text", { x: x + dir * 20, y: y - 17, "text-anchor": "middle", "font-size": 12, "font-weight": 800, fill: color, direction: "ltr", "font-family": "Consolas, monospace" }, "0..N"));
  }
  function drawErdLinks() {
    var stage = document.querySelector(".erd-stage");
    if (!stage) return;
    var svg = stage.querySelector(".erd-svg-overlay");
    if (!svg) return;
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    var stageRect = stage.getBoundingClientRect();
    var w = Math.max(stage.offsetWidth, Math.ceil(stageRect.width));
    var h = Math.max(stage.offsetHeight, Math.ceil(stageRect.height));
    if (!w || !h) return;
    svg.setAttribute("viewBox", "0 0 " + w + " " + h);
    svg.setAttribute("width", String(w));
    svg.setAttribute("height", String(h));

    var fkRows = stage.querySelectorAll("[data-erd-fk-target]");
    var edgeIdx = 0;
    fkRows.forEach(function (fkRow) {
      var targetName = fkRow.getAttribute("data-erd-fk-target");
      var fkCol = fkRow.getAttribute("data-erd-fk-col") || "FK";
      var cardKind = fkRow.getAttribute("data-erd-fk-card") || "1:N";
      var srcCard = fkRow.closest(".erd-card");
      var tgtCard = stage.querySelector('.erd-card[data-erd-entity="' + targetName + '"]');
      if (!srcCard || !tgtCard || srcCard === tgtCard) return;

      var tgtRow = tgtCard.querySelector('[data-erd-pk="true"]') || tgtCard.querySelector(".erd-header") || tgtCard;
      var sCardR = srcCard.getBoundingClientRect();
      var tCardR = tgtCard.getBoundingClientRect();
      var sRowR = fkRow.getBoundingClientRect();
      var tRowR = tgtRow.getBoundingClientRect();

      var sy = (sRowR.top + sRowR.bottom) / 2 - stageRect.top;
      var ty = (tRowR.top + tRowR.bottom) / 2 - stageRect.top;

      var sLeft = sCardR.left - stageRect.left;
      var sRight = sCardR.right - stageRect.left;
      var tLeft = tCardR.left - stageRect.left;
      var tRight = tCardR.right - stageRect.left;

      var offset = (edgeIdx % 3 - 1) * 16;
      var sx, tx, sDir, tDir, pathD, pillX, pillY, minPillX = 4, maxPillX = w - 4;

      if (sRight < tLeft - 24) {
        // Source card is to the left of Target card
        sx = sRight; sDir = 1;
        tx = tLeft; tDir = -1;
        var midX = (sx + tx) / 2 + offset;
        pathD = "M " + sx + " " + sy + " L " + midX + " " + sy + " L " + midX + " " + ty + " L " + tx + " " + ty;
        pillX = midX;
        pillY = Math.max(sy, ty) + 40;
        minPillX = sRight + 10;
        maxPillX = tLeft - 10;
      } else if (tRight < sLeft - 24) {
        // Target card is to the left of Source card
        sx = sLeft; sDir = -1;
        tx = tRight; tDir = 1;
        var midX2 = (sx + tx) / 2 + offset;
        pathD = "M " + sx + " " + sy + " L " + midX2 + " " + sy + " L " + midX2 + " " + ty + " L " + tx + " " + ty;
        pillX = midX2;
        pillY = Math.max(sy, ty) + 40;
        minPillX = tRight + 10;
        maxPillX = sLeft - 10;
      } else {
        // Cards stacked vertically: route around the right corridor
        sx = sRight; sDir = 1;
        tx = tRight; tDir = 1;
        var railX = Math.max(sRight, tRight) + 46 + (edgeIdx % 3) * 20;
        if (railX > w - 12) {
          sx = sLeft; sDir = -1;
          tx = tLeft; tDir = -1;
          railX = Math.min(sLeft, tLeft) - 46 - (edgeIdx % 3) * 20;
        }
        pathD = "M " + sx + " " + sy + " L " + railX + " " + sy + " L " + railX + " " + ty + " L " + tx + " " + ty;
        pillX = railX;
        pillY = (sy + ty) / 2;
      }

      svg.appendChild(el("path", {
        d: pathD,
        fill: "none",
        stroke: "#1e40af",
        "stroke-width": 3,
        "stroke-linecap": "round",
        "stroke-linejoin": "round"
      }));

      // Target side is always 1 (||)
      drawOneMarker(svg, tx, ty, tDir, "#0d9488", "1");
      // Source FK side is 0..N (o<) or 1 (||) for 1:1
      if (cardKind === "1:1") {
        drawOneMarker(svg, sx, sy, sDir, "#1e40af", "1");
      } else {
        drawZeroManyMarker(svg, sx, sy, sDir, "#1e40af");
      }

      // Relationship pill label (kept clear of line & cards)
      var label = fkCol + " (" + cardKind + ")";
      var pillW = Math.max(96, label.length * 6.4 + 18);
      var pillH = 26;
      var clampedX = (maxPillX - minPillX >= pillW)
        ? Math.max(minPillX + pillW / 2, Math.min(maxPillX - pillW / 2, pillX))
        : Math.max(pillW / 2 + 4, Math.min(w - pillW / 2 - 4, pillX));
      var clampedY = Math.max(pillH / 2 + 4, Math.min(h - pillH / 2 - 4, pillY));
      svg.appendChild(el("rect", {
        x: clampedX - pillW / 2,
        y: clampedY - pillH / 2,
        width: pillW,
        height: pillH,
        rx: 7,
        fill: "#dbeafe",
        stroke: "#2563eb",
        "stroke-width": 1.6
      }));
      svg.appendChild(el("text", {
        x: clampedX,
        y: clampedY + 4,
        "text-anchor": "middle",
        "font-size": 10.5,
        "font-weight": 700,
        fill: "#1e3a8a",
        direction: "ltr",
        "font-family": "Consolas, monospace"
      }, label));

      edgeIdx += 1;
    });
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", drawErdLinks);
  } else {
    drawErdLinks();
  }
  window.addEventListener("load", drawErdLinks);
})();
</script>"""

    html_content = f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
  <meta charset="UTF-8">
  <title>תרשימי ארכיטקטורה — תיק פרויקט .NET MAUI</title>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Assistant:wght@400;600;700;800&family=Fira+Code:wght@500;600;700&display=swap');
    * {{ box-sizing: border-box; }}
    body {{ font-family: 'Assistant', 'Segoe UI', Tahoma, sans-serif; background: #ffffff; color: #0f172a; margin: 20px; }}
    .card {{ width: 1360px; max-width: 100%; background: linear-gradient(180deg, #f8fafc 0%, #ffffff 100%); border: 2px solid #cbd5e1; border-radius: 18px; padding: 22px 26px; margin: 0 auto 24px auto; box-shadow: 0 4px 12px rgba(15,23,42,0.06); }}
    h2 {{ color: #0c4a6e; margin: 0 0 16px 0; font-size: 24px; font-weight: 800; text-align: center; }}
    .diagram-visual {{ background: #ffffff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 16px; }}
    /* Overview 4-layer + Side column */
    .ov-layout {{ display: grid; grid-template-columns: 3.1fr 1.15fr; gap: 16px; align-items: stretch; }}
    .ov-main {{ display: flex; flex-direction: column; gap: 9px; }}
    .ov-layer {{ border-radius: 12px; padding: 12px 16px; border: 2px solid; display: flex; justify-content: space-between; align-items: center; gap: 14px; }}
    .ov-views {{ background: #eef2ff; border-color: #818cf8; }}
    .ov-viewmodels {{ background: #f5f3ff; border-color: #a78bfa; }}
    .ov-services {{ background: #f0fdfa; border-color: #2dd4bf; }}
    .ov-models {{ background: #eff6ff; border-color: #60a5fa; }}
    .ov-layer-head {{ display: flex; flex-direction: column; gap: 2px; flex: 1; }}
    .ov-tag {{ font-weight: 800; font-size: 15px; color: #0f172a; }}
    .ov-sub {{ font-size: 12px; color: #475569; font-family: 'Fira Code', Consolas, monospace; direction: ltr; unicode-bidi: isolate; }}
    .ov-pills {{ display: flex; flex-wrap: wrap; gap: 6px; justify-content: flex-end; max-width: 480px; }}
    .ov-pill {{ font-family: 'Fira Code', Consolas, monospace; font-size: 11.5px; font-weight: 600; padding: 3px 9px; border-radius: 7px; background: #ffffff; border: 1px solid #cbd5e1; color: #0f172a; direction: ltr; unicode-bidi: isolate; }}
    .ov-side {{ display: flex; flex-direction: column; gap: 12px; }}
    .ov-side-box {{ flex: 1; border-radius: 12px; padding: 14px; border: 2px solid; display: flex; flex-direction: column; justify-content: center; }}
    .ov-di {{ background: #fffbeb; border-color: #f59e0b; }}
    .ov-tests {{ background: #ecfdf5; border-color: #10b981; }}
    .ov-side-title {{ font-weight: 800; font-size: 14.5px; color: #0f172a; margin-bottom: 6px; direction: ltr; unicode-bidi: isolate; }}
    .ov-di .ov-side-title {{ color: #92400e; }}
    .ov-tests .ov-side-title {{ color: #065f46; }}
    .ov-side-body {{ font-family: 'Fira Code', Consolas, monospace; font-size: 11.5px; color: #334155; line-height: 1.55; direction: ltr; unicode-bidi: isolate; }}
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
    .uml-card {{ background: #ffffff; border: 1.5px solid #94a3b8; border-radius: 10px; overflow: hidden; box-shadow: 0 2px 6px rgba(15,23,42,0.06); }}
    .card-views {{ border-color: #818cf8; }}
    .card-views .uml-header {{ background: linear-gradient(135deg, #4338ca, #6366f1); color: #ffffff; }}
    .card-viewmodels {{ border-color: #a78bfa; }}
    .card-viewmodels .uml-header {{ background: linear-gradient(135deg, #6d28d9, #8b5cf6); color: #ffffff; }}
    .card-base {{ border-color: #7c3aed; }}
    .card-base .uml-header {{ background: linear-gradient(135deg, #4c1d95, #6d28d9); color: #ffffff; }}
    .card-iface {{ border-color: #2dd4bf; }}
    .card-iface .uml-header {{ background: linear-gradient(135deg, #0f766e, #14b8a6); color: #ffffff; }}
    .card-services {{ border-color: #14b8a6; }}
    .card-services .uml-header {{ background: linear-gradient(135deg, #115e59, #0d9488); color: #ffffff; }}
    .card-models {{ border-color: #60a5fa; }}
    .card-models .uml-header {{ background: linear-gradient(135deg, #1d4ed8, #2563eb); color: #ffffff; }}
    .card-dto {{ border-color: #f59e0b; }}
    .card-dto .uml-header {{ background: linear-gradient(135deg, #b45309, #d97706); color: #ffffff; }}
    .uml-header {{ padding: 6px 10px; display: flex; justify-content: space-between; align-items: center; gap: 6px; }}
    .uml-title {{ font-size: 12.5px; font-weight: 800; font-family: 'Fira Code', Consolas, monospace; }}
    .uml-role-tag {{ font-size: 10px; font-weight: 700; padding: 1px 6px; border-radius: 999px; background: rgba(255,255,255,0.22); color: #ffffff; }}
    .uml-member.tag {{ color: #0369a1; font-weight: 700; }}
    .uml-member.cmd {{ color: #6d28d9; font-weight: 700; }}
    .uml-member.mth {{ color: #0f766e; font-weight: 700; }}
    .grid-data {{ display: grid; grid-template-columns: 4fr 3fr; gap: 12px; }}
    .sub-box {{ background: rgba(255,255,255,0.7); border: 1.5px dashed #93c5fd; border-radius: 10px; padding: 8px; }}
    .sub-box.dto-box {{ border-color: #fcd34d; background: #fffbeb; }}
    .sub-hdr {{ font-size: 12px; font-weight: 800; color: #1e40af; margin-bottom: 6px; }}
    .dto-box .sub-hdr {{ color: #92400e; }}
    /* Enriched Screen Flow Cards */
    .sf-cards-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px; margin-top: 6px; }}
    .sf-card {{ background: #ffffff; border: 2px solid #cbd5e1; border-radius: 12px; overflow: hidden; }}
    .sf-card-head {{ padding: 8px 12px; color: #ffffff; text-align: center; }}
    .sf-card-title {{ font-weight: 800; font-size: 13.5px; font-family: Consolas, monospace; }}
    .sf-card-body {{ padding: 10px 12px; }}
    .sf-vm-pill {{ text-align: center; background: #f1f5f9; border: 1px solid #cbd5e1; border-radius: 8px; padding: 4px 8px; font-family: Consolas, monospace; font-size: 11.5px; font-weight: 700; color: #0f172a; margin-bottom: 8px; }}
    .sf-bullets {{ margin: 0; padding-inline-start: 18px; font-size: 11.5px; color: #334155; line-height: 1.5; }}
    .sf-shared-strip {{ margin-top: 12px; padding: 8px 14px; background: #f0fdfa; border: 1.5px solid #5eead4; border-radius: 10px; text-align: center; font-size: 12px; color: #134e4a; font-weight: 600; }}
    /* Visual ERD Cards + Crow's-Foot SVG Overlay */
    .erd-stage {{ position: relative; padding: 18px 12px 26px 12px; }}
    .erd-cards {{ display: grid; gap: 80px 230px; align-items: start; direction: ltr; }}
    .erd-cards-1 {{ grid-template-columns: minmax(300px, 480px); justify-content: center; }}
    .erd-cards-2 {{ grid-template-columns: repeat(2, minmax(290px, 1fr)); }}
    .erd-cards-n {{ grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 96px 190px; }}
    .erd-svg-overlay {{ position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; overflow: visible; z-index: 3; }}
    .erd-card {{ position: relative; z-index: 2; background: #ffffff; border: 2.5px solid #334155; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 12px rgba(15,23,42,0.08); }}
    .erd-blue {{ border-color: #2563eb; }} .erd-blue .erd-header {{ background: #2563eb; }}
    .erd-teal {{ border-color: #0d9488; }} .erd-teal .erd-header {{ background: #0d9488; }}
    .erd-purple {{ border-color: #7c3aed; }} .erd-purple .erd-header {{ background: #7c3aed; }}
    .erd-amber {{ border-color: #d97706; }} .erd-amber .erd-header {{ background: #d97706; }}
    .erd-indigo {{ border-color: #4f46e5; }} .erd-indigo .erd-header {{ background: #4f46e5; }}
    .erd-header {{ padding: 9px 13px; color: #ffffff; display: flex; justify-content: space-between; align-items: center; gap: 8px; }}
    .erd-title {{ font-weight: 800; font-size: 14.5px; font-family: Consolas, monospace; direction: ltr; }}
    .erd-role {{ font-size: 10.5px; background: rgba(255,255,255,0.22); padding: 2px 8px; border-radius: 999px; direction: rtl; white-space: nowrap; }}
    .erd-body {{ padding: 6px 10px 8px 10px; }}
    .erd-row {{ display: flex; align-items: center; gap: 8px; padding: 4px 6px; border-bottom: 1px solid #f1f5f9; font-family: Consolas, monospace; font-size: 11.5px; border-radius: 4px; }}
    .erd-row:last-child {{ border-bottom: none; }}
    .row-hi-pk {{ background: #fefce8; }}
    .row-hi-fk {{ background: #eff6ff; }}
    .erd-badge {{ font-size: 9.5px; font-weight: 800; padding: 1px 6px; border-radius: 4px; min-width: 30px; text-align: center; }}
    .badge-pk {{ background: #fef08a; color: #854d0e; border: 1px solid #eab308; }}
    .badge-fk {{ background: #dbeafe; color: #1e40af; border: 1px solid #60a5fa; }}
    .badge-nn {{ background: #f1f5f9; color: #334155; border: 1px solid #cbd5e1; }}
    .badge-uq {{ background: #f3e8ff; color: #6b21a8; border: 1px solid #c084fc; }}
    .badge-col {{ background: #f8fafc; color: #64748b; border: 1px solid #e2e8f0; }}
    .badge-nav {{ background: #ede9fe; color: #5b21b6; border: 1px solid #a78bfa; }}
    .erd-col-name {{ font-weight: 700; color: #0f172a; flex: 1; }}
    .erd-col-type {{ color: #64748b; font-size: 10.5px; }}
    .erd-nav-head {{ margin-top: 8px; padding-top: 6px; border-top: 1px dashed #cbd5e1; font-size: 10.5px; font-weight: 700; color: #475569; margin-bottom: 4px; }}
    .erd-crows-legend {{ margin-top: 12px; padding: 9px 14px; background: #f8fafc; border: 1.5px solid #cbd5e1; border-radius: 10px; display: flex; flex-wrap: wrap; justify-content: space-between; gap: 10px; align-items: center; font-size: 12px; color: #334155; }}
    .erd-sym-pill {{ display: inline-block; font-family: Consolas, monospace; font-weight: 800; background: #e2e8f0; color: #0f172a; padding: 1px 7px; border-radius: 5px; direction: ltr; unicode-bidi: isolate; }}
    .erd-fk-pills {{ display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }}
    .erd-rel-pill {{ background: #ffffff; border: 1px solid #94a3b8; border-radius: 6px; padding: 2px 8px; font-family: Consolas, monospace; font-size: 11px; direction: ltr; unicode-bidi: isolate; }}
    .erd-notes {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-top: 12px; }}
    .erd-note {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 8px 10px; font-size: 11px; color: #334155; line-height: 1.45; }}
    .erd-note strong {{ display: block; color: #0f172a; margin-bottom: 3px; font-size: 11.5px; }}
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
    </section>{erd_section_html}
  </main>
  {erd_script}
</body>
</html>
"""
    html_path.write_text(html_content, encoding="utf-8")

    captured_pngs = capture_diagram_images(html_path, images_dir)

    flow_img_md = "\n![תרשים זרימת מסכים (Screen Flow)](../Images/Screen-Flow.png)\n" if (images_dir / "Screen-Flow.png").is_file() else ""
    uml_img_md = "\n![תרשים מחלקות (UML Class Diagram)](../Images/Architecture-UML.png)\n" if (images_dir / "Architecture-UML.png").is_file() else ""
    erd_img_md = "\n![תרשים ישויות וקשרים (ERD)](../Images/Architecture-ERD.png)\n" if (images_dir / "Architecture-ERD.png").is_file() else ""
    erd_prompts_md = ""
    if erd_entities and erd_mmd:
        erd_prompts_md = f"""
---

## 3. תרשים ישויות וקשרים (ERD)
{erd_img_md}
```mermaid
{erd_mmd.strip()}
```

### פרומפט שמור ליצירת תרשים ה-ERD בעיצוב גרפי:
> צור תרשים קשרי ישויות (ERD) בסימון Crow's Foot (`||` = בדיוק אחד, `o<` = אפס או רבים) עבור מסד הנתונים SQLite של הפרויקט, כולל סימון `PK`, `FK`, וקווים ברורים בין הטבלאות לפי הגדרת ה-Mermaid שלעיל.
"""

    prompts_md = f"""# תרשימי ארכיטקטורה ופרומפטים לתיק הפרויקט (883589)

קובץ זה נוצר אוטומטית מתוך קוד הפרויקט על ידי `Generate-Architecture-Diagrams.py`.
הוא מכיל את **תרשים זרימת המסכים (Screen Flow Diagram)**, את **תרשים המחלקות (UML Class Diagram)** ואת **תרשים ה-ERD** (כשקיימים מודלי SQLite) — כולל **תמונות PNG ויזואליות מוכנות** (`Learning/Images/Screen-Flow.png`, `Learning/Images/Architecture-UML.png`, ו-`Learning/Images/Architecture-ERD.png`) — לשילוב בפרק **"מבנה / ארכיטקטורה של הפרויקט"** בתיק הפרויקט ובספר הלמידה (`MAUI-Learning-Book.pdf`).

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
{erd_prompts_md}"""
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
