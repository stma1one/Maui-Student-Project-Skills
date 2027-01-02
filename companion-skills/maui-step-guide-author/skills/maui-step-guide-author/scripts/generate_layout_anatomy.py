#!/usr/bin/env python3
"""
generate_layout_anatomy.py
--------------------------
Cross-platform (Windows / macOS / Linux) generator for annotated .NET MAUI
"UI Layout Anatomy" (אנטומיית פריסת המסך) PNG diagrams.

Supports two source-agnostic pipelines:
  - Route A (Live screenshot + zones JSON, e.g., MAUI DevFlow / Android):
      python generate_layout_anatomy.py --screen MapPage \
        --image Learning/Images/MapPage-live.png \
        --zones Learning/Mockups/MapPage-zones.json \
        --density 2.75 --status-bar-px 72 --source live
  - Route B (HTML mockup with [data-guide-overview] & [data-guide-block]):
      python generate_layout_anatomy.py --screen MapPage \
        --mockup Learning/Mockups/MapPage.html --source mockup

Produces:
  - Learning/Images/<ScreenName>-Layout-Anatomy.png (2x retina, print-safe)
  - Optional JSON layout telemetry (--emit-json) for automated checks.

Zero extra Python dependencies beyond Playwright (already in Learning-Book-Requirements.txt).
"""

from __future__ import annotations

import argparse
import base64
import html
import importlib.util
import json
import struct
import sys
from pathlib import Path
from typing import Any

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

ZONE_PALETTE = [
    ("#0284c7", "#e0f2fe"),  # Sky
    ("#0d9488", "#ccfbf1"),  # Teal
    ("#d97706", "#fef3c7"),  # Amber
    ("#7c3aed", "#ede9fe"),  # Violet
    ("#e11d48", "#ffe4e6"),  # Rose
    ("#2563eb", "#dbeafe"),  # Blue
    ("#059669", "#d1fae5"),  # Emerald
    ("#ea580c", "#ffedd5"),  # Orange
]


def read_image_dimensions(image_path: Path) -> tuple[int, int]:
    """Read PNG or JPEG pixel dimensions using Python stdlib only."""
    data = image_path.read_bytes()
    # PNG signature + IHDR chunk
    if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", data[16:24])
        if w > 0 and h > 0:
            return int(w), int(h)
    # JPEG SOF parser
    if len(data) >= 4 and data[:2] == b"\xff\xd8":
        i = 2
        n = len(data)
        while i + 9 < n:
            if data[i] != 0xFF:
                i += 1
                continue
            while i < n and data[i] == 0xFF:
                i += 1
            if i >= n:
                break
            marker = data[i]
            i += 1
            if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                continue
            if i + 2 > n:
                break
            seg_len = struct.unpack(">H", data[i : i + 2])[0]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                if i + 7 <= n:
                    h, w = struct.unpack(">HH", data[i + 3 : i + 7])
                    if w > 0 and h > 0:
                        return int(w), int(h)
                break
            i += seg_len
    raise ValueError(f"Unsupported or unreadable image dimensions for: {image_path}")


def normalize_zones(
    raw_zones: list[dict[str, Any]],
    img_height: int,
    density: float = 1.0,
    status_bar_px: int = 0,
) -> list[dict[str, Any]]:
    """Normalize raw zone definitions into clamped fractional coordinates (0..1) sorted top-to-bottom."""
    if img_height <= 0:
        raise ValueError(f"Invalid image height: {img_height}")
    if density <= 0:
        raise ValueError(f"Density must be > 0, got {density}")

    normalized: list[dict[str, Any]] = []
    for idx, z in enumerate(raw_zones):
        label = str(z.get("label") or z.get("name") or f"Zone {idx + 1}").strip()
        control = str(z.get("control") or z.get("xaml") or z.get("role") or "").strip()
        note = str(z.get("note") or z.get("description") or "").strip()

        if "top_pct" in z and "height_pct" in z:
            top_frac = float(z["top_pct"]) / 100.0
            h_frac = float(z["height_pct"]) / 100.0
        elif "y" in z and "height" in z:
            top_px = float(status_bar_px) + float(z["y"]) * float(density)
            h_px = float(z["height"]) * float(density)
            top_frac = top_px / float(img_height)
            h_frac = h_px / float(img_height)
        elif "top" in z and "bottom" in z:
            top_px = float(status_bar_px) + float(z["top"]) * float(density)
            bot_px = float(status_bar_px) + float(z["bottom"]) * float(density)
            top_frac = top_px / float(img_height)
            h_frac = max(0.0, bot_px - top_px) / float(img_height)
        else:
            raise ValueError(
                f"Zone #{idx + 1} ({label!r}) must define (top_pct, height_pct), (y, height), or (top, bottom)."
            )

        top_frac = max(0.0, min(0.98, top_frac))
        h_frac = max(0.02, min(1.0 - top_frac, h_frac))
        mid_frac = top_frac + h_frac / 2.0

        accent, tint = ZONE_PALETTE[idx % len(ZONE_PALETTE)]
        if z.get("color"):
            accent = str(z["color"]).strip()

        normalized.append(
            {
                "index": idx + 1,
                "label": label,
                "control": control,
                "note": note,
                "top_frac": top_frac,
                "height_frac": h_frac,
                "mid_frac": mid_frac,
                "accent": accent,
                "tint": tint,
            }
        )

    normalized.sort(key=lambda item: item["top_frac"])
    for new_idx, item in enumerate(normalized, start=1):
        item["index"] = new_idx
        accent, tint = ZONE_PALETTE[(new_idx - 1) % len(ZONE_PALETTE)]
        if not raw_zones or not any(r.get("color") for r in raw_zones):
            item["accent"] = accent
            item["tint"] = tint
    return normalized


def resolve_card_positions(
    zones: list[dict[str, Any]],
    frame_top: float,
    frame_height: float,
    card_height: float = 64.0,
    gap: float = 10.0,
) -> tuple[list[float], float]:
    """Place external rail cards near zone midpoints and guarantee zero vertical overlap."""
    if not zones:
        return [], frame_top + frame_height

    desired = [frame_top + z["mid_frac"] * frame_height - card_height / 2.0 for z in zones]
    tops = list(desired)

    # Top-down sweep: enforce minimum spacing and frame_top floor
    for i in range(len(tops)):
        min_y = frame_top if i == 0 else tops[i - 1] + card_height + gap
        if tops[i] < min_y:
            tops[i] = min_y

    # Gentle bottom-up pull when cards overflow below frame bottom and slack exists above
    frame_bottom = frame_top + frame_height
    if tops and tops[-1] + card_height > frame_bottom:
        overflow = (tops[-1] + card_height) - frame_bottom
        slack_top = max(0.0, tops[0] - frame_top)
        shift = min(overflow, slack_top)
        if shift > 0:
            tops = [y - shift for y in tops]
            for i in range(1, len(tops)):
                min_y = tops[i - 1] + card_height + gap
                if tops[i] < min_y:
                    tops[i] = min_y

    required_bottom = max(frame_bottom, (tops[-1] + card_height) if tops else frame_bottom)
    return tops, required_bottom


def build_anatomy_html(
    screen_name: str,
    image_b64: str,
    image_mime: str,
    img_width: int,
    img_height: int,
    zones: list[dict[str, Any]],
    source_kind: str,
    title: str | None = None,
) -> tuple[str, int, int, dict[str, Any]]:
    """Build a self-contained HTML+SVG diagram document with external RTL label rail."""
    # Scale device image to a clean 360px frame width (preserving aspect ratio)
    frame_w = 360.0
    scale = frame_w / float(max(img_width, 1))
    frame_h = max(240.0, min(780.0, round(img_height * scale)))
    if img_height * scale > 780.0:
        scale = 780.0 / float(img_height)
        frame_w = round(img_width * scale)
        frame_h = 780.0

    pad_x = 28.0
    header_h = 74.0
    footer_h = 34.0
    connector_w = 72.0
    rail_w = 350.0  # Proportional external rail (>> 18% of frame_w)

    frame_left = pad_x + 12.0
    frame_top = header_h + 14.0
    rail_left = frame_left + frame_w + connector_w

    has_notes = any(z["note"] for z in zones)
    card_h = 74.0 if has_notes else 58.0
    card_tops, content_bottom = resolve_card_positions(zones, frame_top, frame_h, card_height=card_h, gap=10.0)

    canvas_w = int(round(rail_left + rail_w + pad_x))
    canvas_h = int(round(content_bottom + footer_h + 18.0))

    safe_screen = html.escape(screen_name)
    safe_title = html.escape(title or f"אנטומיית פריסת המסך — {screen_name}")

    if source_kind == "live":
        badge_text = "צילום ריצה חי — MAUI DevFlow"
        badge_bg = "#ccfbf1"
        badge_fg = "#0f766e"
        badge_border = "#14b8a6"
    else:
        badge_text = "מודל לימודי — HTML (אינו צילום אמולטור)"
        badge_bg = "#fef3c7"
        badge_fg = "#92400e"
        badge_border = "#f59e0b"

    # Build zone overlays (subtle outer-right edge highlight — never blocking inner UI controls)
    zone_rects_svg: list[str] = []
    connectors_svg: list[str] = []
    cards_html: list[str] = []
    telemetry_zones: list[dict[str, Any]] = []

    for z, card_top in zip(zones, card_tops):
        zy = frame_top + z["top_frac"] * frame_h
        zh = max(14.0, z["height_frac"] * frame_h)
        z_mid_y = zy + zh / 2.0
        card_mid_y = card_top + card_h / 2.0
        accent = z["accent"]
        idx = z["index"]

        # Dashed zone outline + crisp right-edge accent bar inside frame edge
        zone_rects_svg.append(
            f'<rect x="{frame_left + 1.5:.1f}" y="{zy:.1f}" width="{frame_w - 3.0:.1f}" height="{zh:.1f}" '
            f'rx="5" fill="{accent}" fill-opacity="0.06" stroke="{accent}" stroke-width="1.6" stroke-dasharray="5 3" />'
        )
        zone_rects_svg.append(
            f'<rect x="{frame_left + frame_w - 5.0:.1f}" y="{zy:.1f}" width="5.0" height="{zh:.1f}" '
            f'rx="2" fill="{accent}" />'
        )

        # Orthogonal connector from frame right edge -> rail card left edge
        x_start = frame_left + frame_w + 2.0
        x_end = rail_left - 4.0
        # Stagger vertical bend slightly by index so parallel lines stay visually distinct
        bend_ratio = 0.35 + ((idx % 4) * 0.10)
        x_mid = x_start + (x_end - x_start) * bend_ratio

        connectors_svg.append(
            f'<path d="M {x_start:.1f},{z_mid_y:.1f} H {x_mid:.1f} V {card_mid_y:.1f} H {x_end:.1f}" '
            f'fill="none" stroke="{accent}" stroke-width="2.0" stroke-linecap="round" stroke-linejoin="round" />'
        )
        connectors_svg.append(
            f'<circle cx="{x_start:.1f}" cy="{z_mid_y:.1f}" r="4.2" fill="#ffffff" stroke="{accent}" stroke-width="2.2" />'
        )
        connectors_svg.append(
            f'<circle cx="{x_end:.1f}" cy="{card_mid_y:.1f}" r="3.6" fill="{accent}" />'
        )

        safe_label = html.escape(z["label"])
        safe_ctrl = html.escape(z["control"])
        safe_note = html.escape(z["note"])
        ctrl_html = f'<div class="zone-ctrl" dir="ltr">{safe_ctrl}</div>' if safe_ctrl else ""
        note_html = f'<div class="zone-note" dir="auto">{safe_note}</div>' if safe_note else ""

        cards_html.append(
            f'<div class="zone-card" style="top:{card_top:.1f}px; height:{card_h:.1f}px; border-right:4px solid {accent};">'
            f'  <div class="zone-badge" style="background:{accent};">{idx}</div>'
            f'  <div class="zone-body">'
            f'    <div class="zone-label">{safe_label}</div>'
            f'    {ctrl_html}{note_html}'
            f'  </div>'
            f'</div>'
        )

        telemetry_zones.append(
            {
                "index": idx,
                "label": z["label"],
                "control": z["control"],
                "zone_y": round(zy, 1),
                "zone_h": round(zh, 1),
                "card_top": round(card_top, 1),
                "card_bottom": round(card_top + card_h, 1),
            }
        )

    doc_html = f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
<meta charset="UTF-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: {canvas_w}px;
    height: {canvas_h}px;
    background: #f8fafc;
    font-family: 'Assistant', 'Segoe UI', 'DejaVu Sans', Tahoma, Arial, sans-serif;
    color: #0f172a;
    overflow: hidden;
    position: relative;
  }}
  .stage {{
    width: {canvas_w}px;
    height: {canvas_h}px;
    position: relative;
    background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
    border: 1.5px solid #cbd5e1;
    border-radius: 14px;
    overflow: hidden;
  }}
  .header {{
    position: absolute;
    top: 0; left: 0; right: 0;
    height: {header_h:.0f}px;
    padding: 14px {pad_x:.0f}px;
    background: #f1f5f9;
    border-bottom: 1.5px solid #cbd5e1;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 14px;
  }}
  .header-titles {{ display: flex; flex-direction: column; gap: 2px; }}
  .title {{ font-size: 16px; font-weight: 800; color: #0f172a; }}
  .subtitle {{ font-size: 11.5px; font-weight: 600; color: #475569; direction: ltr; text-align: right; }}
  .source-badge {{
    font-size: 11px;
    font-weight: 700;
    padding: 5px 11px;
    border-radius: 999px;
    background: {badge_bg};
    color: {badge_fg};
    border: 1.5px solid {badge_border};
    white-space: nowrap;
  }}
  .device-frame {{
    position: absolute;
    left: {frame_left - 6.0:.1f}px;
    top: {frame_top - 6.0:.1f}px;
    width: {frame_w + 12.0:.1f}px;
    height: {frame_h + 12.0:.1f}px;
    background: #0f172a;
    border-radius: 16px;
    padding: 6px;
    box-shadow: 0 8px 22px rgba(15, 23, 42, 0.14);
  }}
  .device-frame img {{
    width: {frame_w:.1f}px;
    height: {frame_h:.1f}px;
    display: block;
    border-radius: 10px;
    object-fit: fill;
    background: #ffffff;
  }}
  svg.overlay {{
    position: absolute;
    inset: 0;
    width: {canvas_w}px;
    height: {canvas_h}px;
    pointer-events: none;
  }}
  .rail {{
    position: absolute;
    left: {rail_left:.1f}px;
    top: 0;
    width: {rail_w:.1f}px;
    height: {canvas_h}px;
  }}
  .zone-card {{
    position: absolute;
    left: 0;
    right: 0;
    background: #ffffff;
    border: 1.2px solid #cbd5e1;
    border-radius: 9px;
    padding: 7px 10px;
    display: flex;
    align-items: center;
    gap: 10px;
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.05);
    direction: rtl;
  }}
  .zone-badge {{
    width: 24px;
    height: 24px;
    border-radius: 50%;
    color: #ffffff;
    font-size: 12px;
    font-weight: 800;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }}
  .zone-body {{
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }}
  .zone-label {{
    font-size: 12.5px;
    font-weight: 700;
    color: #0f172a;
    line-height: 1.25;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  .zone-ctrl {{
    font-family: 'Fira Code', Consolas, 'DejaVu Sans Mono', monospace;
    font-size: 10.5px;
    font-weight: 600;
    color: #0369a1;
    text-align: right;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  .zone-note {{
    font-size: 10.5px;
    color: #475569;
    line-height: 1.2;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  .footer {{
    position: absolute;
    left: {pad_x:.0f}px;
    right: {pad_x:.0f}px;
    bottom: 8px;
    font-size: 10.5px;
    color: #64748b;
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-top: 1px solid #e2e8f0;
    padding-top: 5px;
  }}
</style>
</head>
<body>
  <div class="stage">
    <div class="header">
      <div class="header-titles">
        <div class="title">{safe_title}</div>
        <div class="subtitle">UI Layout Anatomy — {safe_screen}</div>
      </div>
      <div class="source-badge">{badge_text}</div>
    </div>
    <div class="device-frame">
      <img src="data:{image_mime};base64,{image_b64}" alt="{safe_screen}" />
    </div>
    <svg class="overlay" viewBox="0 0 {canvas_w} {canvas_h}" xmlns="http://www.w3.org/2000/svg">
      {''.join(zone_rects_svg)}
      {''.join(connectors_svg)}
    </svg>
    <div class="rail">
      {''.join(cards_html)}
    </div>
    <div class="footer">
      <span>מסילת תוויות חיצונית — ללא חפיפה עם פקדי המסך</span>
      <span dir="ltr">Generated by Generate-Layout-Anatomy.py ({len(zones)} zones)</span>
    </div>
  </div>
</body>
</html>"""

    telemetry = {
        "screen": screen_name,
        "source": source_kind,
        "canvas_width": canvas_w,
        "canvas_height": canvas_h,
        "frame_width": frame_w,
        "frame_height": frame_h,
        "rail_width": rail_w,
        "rail_ratio": round(rail_w / frame_w, 3),
        "zones": telemetry_zones,
    }
    return doc_html, canvas_w, canvas_h, telemetry


def capture_from_mockup(
    mockup_path: Path,
    viewport_width: int = 420,
    viewport_height: int = 860,
) -> tuple[bytes, int, int, list[dict[str, Any]]]:
    """Capture [data-guide-overview] PNG and auto-measure [data-guide-block] relative bounds via Playwright."""
    from playwright.sync_api import sync_playwright

    mockup_uri = mockup_path.resolve().as_uri()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(
                viewport={"width": viewport_width, "height": viewport_height},
                device_scale_factor=2,
            )
            page.goto(mockup_uri, wait_until="networkidle")
            overview = page.locator("[data-guide-overview]").first
            if overview.count() == 0:
                raise RuntimeError(f"Mockup {mockup_path} is missing a [data-guide-overview] container.")

            png_bytes = overview.screenshot(type="png")
            measured = page.evaluate(
                """() => {
                    const ov = document.querySelector('[data-guide-overview]');
                    const oRect = ov.getBoundingClientRect();
                    const blocks = Array.from(ov.querySelectorAll('[data-guide-block]'));
                    return {
                        width: Math.max(1, Math.round(oRect.width)),
                        height: Math.max(1, Math.round(oRect.height)),
                        zones: blocks.map((el, i) => {
                            const r = el.getBoundingClientRect();
                            const blockId = el.getAttribute('data-guide-block') || `block-${i + 1}`;
                            const label = el.getAttribute('data-guide-label') || `Row ${i} — ${blockId}`;
                            const control = el.getAttribute('data-guide-control') || blockId;
                            const note = el.getAttribute('data-guide-note') || '';
                            return {
                                label,
                                control,
                                note,
                                top_pct: ((r.top - oRect.top) / Math.max(1, oRect.height)) * 100.0,
                                height_pct: (r.height / Math.max(1, oRect.height)) * 100.0,
                            };
                        }),
                    };
                }"""
            )
        finally:
            browser.close()

    if not measured["zones"]:
        raise RuntimeError(f"Mockup {mockup_path} contains zero [data-guide-block] elements inside [data-guide-overview].")
    return png_bytes, int(measured["width"]), int(measured["height"]), list(measured["zones"])


def render_html_to_png(doc_html: str, width: int, height: int, output_path: Path) -> None:
    """Render the self-contained anatomy HTML canvas to a 2x retina PNG via Playwright Chromium."""
    from playwright.sync_api import sync_playwright

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=2)
            page.set_content(doc_html, wait_until="load")
            page.locator(".stage").screenshot(path=str(output_path), type="png")
        finally:
            browser.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate annotated UI Layout Anatomy (אנטומיית פריסת המסך) PNG diagrams for .NET MAUI guides."
    )
    parser.add_argument("--project-root", default=None, help="MAUI project root (default: parent of Scripts/ or cwd)")
    parser.add_argument("--screen", required=True, help="Screen name (e.g., MapPage -> Learning/Images/MapPage-Layout-Anatomy.png)")
    parser.add_argument("--image", default=None, help="Route A: path to live screenshot PNG/JPEG (e.g., Learning/Images/MapPage-live.png)")
    parser.add_argument("--zones", default=None, help="Route A: path to JSON file (list of zone objects or {'zones': [...]})")
    parser.add_argument("--mockup", default=None, help="Route B: path to HTML mockup with [data-guide-overview] and [data-guide-block]")
    parser.add_argument("--source", choices=["live", "mockup", "auto"], default="auto", help="Explicit source label badge (default: auto)")
    parser.add_argument("--density", type=float, default=1.0, help="Display density multiplier for DIP -> px conversion in Route A (default: 1.0)")
    parser.add_argument("--status-bar-px", type=int, default=0, help="Status-bar top inset in physical pixels for Route A (default: 0)")
    parser.add_argument("--title", default=None, help="Optional custom Hebrew diagram title")
    parser.add_argument("--output", default=None, help="Optional explicit output PNG path (default: Learning/Images/<Screen>-Layout-Anatomy.png)")
    parser.add_argument("--emit-json", default=None, help="Optional path to write layout telemetry JSON for automated checks")
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if importlib.util.find_spec("playwright") is None:
        print(
            "Error: playwright is required to render UI Layout Anatomy PNGs. "
            "Install with: python -m pip install -r Scripts/Learning-Book-Requirements.txt && python -m playwright install chromium",
            file=sys.stderr,
        )
        return 2

    if not args.image and not args.mockup:
        print("Error: specify either --image + --zones (Route A) or --mockup (Route B).", file=sys.stderr)
        return 2
    if args.image and args.mockup:
        print("Error: pass either --image (Route A) or --mockup (Route B), not both.", file=sys.stderr)
        return 2

    project_root = Path(args.project_root).resolve() if args.project_root else Path.cwd().resolve()
    output_path = (
        Path(args.output).resolve()
        if args.output
        else (project_root / "Learning" / "Images" / f"{args.screen}-Layout-Anatomy.png").resolve()
    )

    if args.image:
        img_path = Path(args.image).resolve()
        if not img_path.is_file():
            print(f"Error: screenshot image not found: {img_path}", file=sys.stderr)
            return 2
        if not args.zones:
            print("Error: --zones <json> is required when using --image (Route A).", file=sys.stderr)
            return 2
        zones_path = Path(args.zones).resolve()
        if not zones_path.is_file():
            print(f"Error: zones JSON file not found: {zones_path}", file=sys.stderr)
            return 2

        raw_payload = json.loads(zones_path.read_text(encoding="utf-8-sig"))
        raw_zones = raw_payload["zones"] if isinstance(raw_payload, dict) and "zones" in raw_payload else raw_payload
        if not isinstance(raw_zones, list) or not raw_zones:
            print("Error: zones JSON must be a non-empty list or contain a non-empty 'zones' array.", file=sys.stderr)
            return 2

        img_w, img_h = read_image_dimensions(img_path)
        zones = normalize_zones(raw_zones, img_h, density=args.density, status_bar_px=args.status_bar_px)
        img_bytes = img_path.read_bytes()
        ext = img_path.suffix.lower().lstrip(".")
        mime = "image/jpeg" if ext in ("jpg", "jpeg") else "image/png"
        source_kind = "live" if args.source == "auto" else args.source
    else:
        mockup_path = Path(args.mockup).resolve()
        if not mockup_path.is_file():
            print(f"Error: mockup HTML file not found: {mockup_path}", file=sys.stderr)
            return 2
        img_bytes, img_w, img_h, measured_zones = capture_from_mockup(mockup_path)
        zones = normalize_zones(measured_zones, img_h, density=1.0, status_bar_px=0)
        mime = "image/png"
        source_kind = "mockup" if args.source == "auto" else args.source

    img_b64 = base64.b64encode(img_bytes).decode("ascii")
    doc_html, canvas_w, canvas_h, telemetry = build_anatomy_html(
        screen_name=args.screen,
        image_b64=img_b64,
        image_mime=mime,
        img_width=img_w,
        img_height=img_h,
        zones=zones,
        source_kind=source_kind,
        title=args.title,
    )
    render_html_to_png(doc_html, canvas_w, canvas_h, output_path)

    if args.emit_json:
        json_path = Path(args.emit_json).resolve()
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(json.dumps(telemetry, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[OK] Generated UI Layout Anatomy ({source_kind}, {len(zones)} zones): {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
