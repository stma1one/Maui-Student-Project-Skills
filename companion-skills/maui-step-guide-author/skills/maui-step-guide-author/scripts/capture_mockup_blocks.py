#!/usr/bin/env python3
"""Capture a reusable HTML visual model into overview and block snapshots."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


def safe_name(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "-", value.strip()).strip("-")
    return cleaned or "block"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Capture marked learning-guide mockup blocks.")
    parser.add_argument("--mockup", required=True, help="Path to Learning/Mockups/<ScreenName>.html")
    parser.add_argument("--screen", help="Output prefix; defaults to the mockup filename")
    parser.add_argument("--output-dir", help="Defaults to <project root>/Learning/Images")
    parser.add_argument("--overview-selector", default="[data-guide-overview]")
    parser.add_argument("--block-selector", default="[data-guide-block]")
    parser.add_argument("--viewport-width", type=int, default=None, help="Optional explicit viewport width in pixels (otherwise auto-sized from [data-guide-overview] scrollWidth + 64px)")
    parser.add_argument("--viewport-height", type=int, default=None, help="Optional explicit viewport height in pixels (otherwise auto-sized from [data-guide-overview] scrollHeight + 64px)")
    return parser.parse_args()


def assert_not_clipped(locator, label: str, viewport_width: int) -> None:
    """Fail fast if a block or overview extends outside the horizontal viewport bounds (prevents clipped RTL/wide PNGs)."""
    box = locator.bounding_box()
    if box is None:
        raise RuntimeError(f"Clipping guard failed: '{label}' is not visible or has no bounding box.")
    x = float(box["x"])
    width = float(box["width"])
    right = x + width
    if x < -0.5 or right > (viewport_width + 0.5):
        raise RuntimeError(
            f"Clipping guard failed for '{label}': bounding box [x={x:.1f}, width={width:.1f}, right={right:.1f}] "
            f"overflows viewport width ({viewport_width}px). In RTL or wide diagrams, increase --viewport-width or constrain layout with max-width."
        )


def main() -> int:
    args = parse_args()
    mockup = Path(args.mockup).resolve()
    if not mockup.is_file():
        print(f"Mockup file was not found: {mockup}", file=sys.stderr)
        return 2

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Missing Playwright. Run: python -m pip install -r Scripts/Learning-Book-Requirements.txt", file=sys.stderr)
        return 3

    screen = safe_name(args.screen or mockup.stem)
    output_dir = Path(args.output_dir).resolve() if args.output_dir else mockup.parent.parent / "Images"
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, object] = {"screen": screen, "mockup": str(mockup), "overview": None, "blocks": []}

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            initial_width = args.viewport_width if args.viewport_width is not None else 430
            initial_height = args.viewport_height if args.viewport_height is not None else 950
            page = browser.new_page(viewport={"width": initial_width, "height": initial_height}, device_scale_factor=2)
            page.goto(mockup.as_uri(), wait_until="networkidle")
            page.evaluate("() => (document.fonts && document.fonts.ready) ? document.fonts.ready : Promise.resolve()")

            overview = page.locator(args.overview_selector)
            if overview.count() != 1:
                raise RuntimeError(f"Overview selector {args.overview_selector!r} matched {overview.count()} elements; expected exactly one.")

            # Auto-fit viewport to [data-guide-overview] scrollWidth / scrollHeight + 64px safety margin
            dims = overview.evaluate(
                """(el) => ({
                    scrollWidth: Math.ceil(Math.max(el.scrollWidth, el.getBoundingClientRect().width)),
                    scrollHeight: Math.ceil(Math.max(el.scrollHeight, el.getBoundingClientRect().height)),
                })"""
            )
            target_width = args.viewport_width if args.viewport_width is not None else max(430, int(dims["scrollWidth"]) + 64)
            target_height = args.viewport_height if args.viewport_height is not None else max(950, int(dims["scrollHeight"]) + 64)
            if target_width != initial_width or target_height != initial_height:
                page.set_viewport_size({"width": target_width, "height": target_height})
                page.evaluate("() => (document.fonts && document.fonts.ready) ? document.fonts.ready : Promise.resolve()")

            manifest["viewport"] = {"width": target_width, "height": target_height}

            # Clipping Guard before capturing overview
            assert_not_clipped(overview, f"overview ({args.overview_selector})", target_width)
            overview_path = output_dir / f"{screen}-overview.png"
            overview.screenshot(path=str(overview_path))
            manifest["overview"] = str(overview_path)

            blocks = page.locator(args.block_selector)
            if blocks.count() == 0:
                raise RuntimeError(f"Block selector {args.block_selector!r} matched no elements.")

            for index in range(blocks.count()):
                block = blocks.nth(index)
                label = safe_name(block.get_attribute("data-guide-block") or f"block{index + 1}")
                # Clipping Guard before capturing each block
                assert_not_clipped(block, f"block '{label}'", target_width)
                block_path = output_dir / f"{screen}-block{index + 1}-{label}.png"
                block.screenshot(path=str(block_path))
                manifest["blocks"].append({"name": label, "path": str(block_path)})

            # Inject an Android 14 / Material 3 phone chrome wrapper for mobile-width mockups (<= 430px)
            is_mobile_mockup = int(dims["scrollWidth"]) <= 430 and (args.viewport_width is None or args.viewport_width <= 460)
            if is_mobile_mockup:
                android_path = output_dir / f"{screen}-android.png"
                android_vw = 412
                android_vh = max(915, target_height)
                page.set_viewport_size({"width": android_vw, "height": android_vh})
                page.evaluate(
                    """(selector) => {
                        const target = document.querySelector(selector);
                        if (!target) return;
                        const shell = document.createElement('div');
                        shell.setAttribute('data-android-device-frame', 'true');
                        shell.style.cssText = 'width:396px;margin:8px auto;background:#ffffff;border:8px solid #1e293b;border-radius:36px;overflow:hidden;box-shadow:0 10px 25px rgba(0,0,0,0.18);font-family:Roboto,Segoe UI,sans-serif;';
                        const statusBar = document.createElement('div');
                        statusBar.style.cssText = 'display:flex;justify-content:space-between;align-items:center;padding:8px 18px 6px 18px;background:#0f172a;color:#f8fafc;font-size:12px;font-weight:600;direction:ltr;';
                        statusBar.innerHTML = '<span>09:41</span><span style="width:10px;height:10px;background:#020617;border-radius:50%;display:inline-block;"></span><span>5G &bull; 100%</span>';
                        const contentWrap = document.createElement('div');
                        contentWrap.style.cssText = 'padding:8px;';
                        target.parentNode.insertBefore(shell, target);
                        contentWrap.appendChild(target);
                        const navBar = document.createElement('div');
                        navBar.style.cssText = 'display:flex;justify-content:center;align-items:center;padding:10px 0 12px 0;background:#f8fafc;border-top:1px solid #e2e8f0;';
                        navBar.innerHTML = '<div style="width:108px;height:4px;background:#334155;border-radius:999px;"></div>';
                        shell.appendChild(statusBar);
                        shell.appendChild(contentWrap);
                        shell.appendChild(navBar);
                    }""",
                    args.overview_selector,
                )
                android_frame = page.locator("[data-android-device-frame]")
                if android_frame.count() == 1:
                    assert_not_clipped(android_frame, "android-device-frame", android_vw)
                    android_frame.screenshot(path=str(android_path))
                    manifest["android"] = str(android_path)

            browser.close()
    except Exception as error:
        print(f"Snapshot capture failed: {error}", file=sys.stderr)
        return 4

    manifest_path = output_dir / f"{screen}-snapshots.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Captured {len(manifest['blocks'])} blocks and wrote {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
