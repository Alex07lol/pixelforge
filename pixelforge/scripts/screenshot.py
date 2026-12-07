"""Screenshot Capture Engine for PixelForge (exact viewport dimensions, DPR=1)."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from PIL import Image


def capture_screenshot(
    target: str,
    output_path: str | Path,
    width: int,
    height: int,
    wait_ms: int = 300,
) -> dict[str, Any]:
    """Capture an exact-dimension screenshot of a URL or local HTML file using Playwright."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Playwright is not installed. Install with `pip install playwright && playwright install chromium`."
        ) from exc

    out = Path(output_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    url = target
    target_path = Path(target)
    if target_path.exists():
        url = target_path.resolve().as_uri()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": int(width), "height": int(height)},
            device_scale_factor=1,
        )
        page = context.new_page()
        page.goto(url, wait_until="networkidle")
        if wait_ms > 0:
            page.wait_for_timeout(wait_ms)
        page.screenshot(path=str(out), full_page=False)
        context.close()
        browser.close()

    with Image.open(out) as img:
        actual_w, actual_h = img.size

    return {
        "target": url,
        "output_path": str(out),
        "requested": {"width": int(width), "height": int(height)},
        "actual": {"width": actual_w, "height": actual_h},
        "dimension_match": (actual_w == int(width) and actual_h == int(height)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Capture exact-dimension UI screenshot via Playwright.")
    parser.add_argument("target", help="URL or local HTML file path")
    parser.add_argument("--out", "-o", required=True, help="Output PNG path")
    parser.add_argument("--width", type=int, required=True, help="Exact viewport width")
    parser.add_argument("--height", type=int, required=True, help="Exact viewport height")
    parser.add_argument("--wait-ms", type=int, default=300, help="Extra settle time in ms")
    args = parser.parse_args()
    res = capture_screenshot(args.target, args.out, args.width, args.height, wait_ms=args.wait_ms)
    print(f"Captured {res['actual']['width']}x{res['actual']['height']} -> {res['output_path']}")


if __name__ == "__main__":
    main()
