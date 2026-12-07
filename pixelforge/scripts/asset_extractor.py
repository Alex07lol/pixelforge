"""Asset Extraction & Visual Property Synthesizer for PixelForge."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

from alpha_analyzer import analyze_alpha
from border_analyzer import analyze_border_and_shape
from common import ensure_dir, load_json, load_rgba, rgba_to_hex, save_json
from gradient_analyzer import analyze_gradient
from shadow_analyzer import analyze_shadow


def detect_border_and_radius(patch_rgba: np.ndarray) -> dict[str, Any]:
    """Detect uniform border thickness/colour and corner rounding on a rectangular region."""
    h, w, _ = patch_rgba.shape
    if h < 6 or w < 6:
        return {"border": None, "border_radius": {"top_left": 0, "top_right": 0, "bottom_right": 0, "bottom_left": 0}}

    rgb = patch_rgba[:, :, :3].astype(np.int16)
    center = np.median(patch_rgb := rgb[h // 4 : max(h // 4 + 1, 3 * h // 4), w // 4 : max(w // 4 + 1, 3 * w // 4)], axis=(0, 1))
    top_row = np.median(rgb[0, w // 4 : max(w // 4 + 1, 3 * w // 4)], axis=0)
    diff = float(np.max(np.abs(top_row - center)))

    border_info = None
    if diff > 15.0:
        thickness = 0
        for t in range(min(8, h // 4)):
            row_med = np.median(rgb[t, w // 4 : max(w // 4 + 1, 3 * w // 4)], axis=0)
            if float(np.max(np.abs(row_med - top_row))) < 10.0:
                thickness += 1
            else:
                break
        if thickness > 0:
            border_info = {
                "thickness": thickness,
                "color_hex": rgba_to_hex([int(round(x)) for x in top_row] + [255]),
            }

    # Estimate corner radius by checking how many corner pixels match outer corner vs interior
    def _corner_radius(corner_patch: np.ndarray) -> int:
        corner_px = corner_patch[0, 0]
        matches = np.all(np.abs(corner_patch.astype(np.int16) - corner_px.astype(np.int16)) < 12, axis=2)
        # Count diagonal extent of background-matching corner pixels
        diag = 0
        for d in range(min(corner_patch.shape[0], corner_patch.shape[1])):
            if matches[d, 0] and matches[0, d]:
                diag = d + 1
            else:
                break
        return max(0, diag - 1)

    cs = min(16, h // 3, w // 3)
    radii = {"top_left": 0, "top_right": 0, "bottom_right": 0, "bottom_left": 0}
    if cs >= 3:
        radii = {
            "top_left": _corner_radius(patch_rgba[:cs, :cs, :3]),
            "top_right": _corner_radius(np.fliplr(patch_rgba[:cs, -cs:, :3])),
            "bottom_right": _corner_radius(np.flipud(np.fliplr(patch_rgba[-cs:, -cs:, :3]))),
            "bottom_left": _corner_radius(np.flipud(patch_rgba[-cs:, :cs, :3])),
        }

    return {"border": border_info, "border_radius": radii}


def _infer_interactivity(reg: dict[str, Any], matched_typo: dict[str, Any] | None) -> dict[str, Any]:
    """Infer whether a region represents a clickable/interactive UI control."""
    kind = reg.get("kind", "region")
    bx = reg["bbox"]
    text = (matched_typo or {}).get("text", "").strip()
    lower = text.lower()

    if kind == "button_or_bar":
        return {"is_interactive": True, "role": "button", "label": text or None}
    if kind == "icon_or_badge" and 16 <= bx["width"] <= 64 and 16 <= bx["height"] <= 64:
        return {"is_interactive": True, "role": "icon_button", "label": text or None}
    if any(k in lower for k in ("forgot", "register", "website", "learn more", "sign up")):
        return {"is_interactive": True, "role": "link", "label": text}
    if lower in ("home", "servers", "settings", "about", "profile", "friends"):
        return {"is_interactive": True, "role": "nav_item", "label": text}
    if lower in ("email", "password", "username", "search"):
        return {"is_interactive": True, "role": "input", "label": text}
    return {"is_interactive": False, "role": "none", "label": text or None}


def extract_assets_and_elements(
    regions_json_path: str | Path,
    output_dir: str | Path,
    typography_json_path: str | Path | None = None,
    mode: str = "demo",
) -> dict[str, Any]:
    """Build asset-manifest.json, elements.json, and measurements.json from regions.json."""
    if mode not in ("demo", "production", "improve"):
        raise ValueError(f"Unsupported mode: {mode}. Expected 'demo', 'production', or 'improve'.")
    regions_data = load_json(regions_json_path)
    out = ensure_dir(output_dir)
    assets_dir = ensure_dir(out / "assets")

    typo_map: list[dict[str, Any]] = []
    if typography_json_path and Path(typography_json_path).exists():
        typo_map = load_json(typography_json_path).get("text_elements", [])

    elements: list[dict[str, Any]] = []
    assets: list[dict[str, Any]] = []
    measurements: list[dict[str, Any]] = []

    working_copy_path = regions_data.get("image", {}).get("working_copy_path")
    canvas_rgba = load_rgba(working_copy_path) if working_copy_path and Path(working_copy_path).exists() else None

    for reg in regions_data.get("flat_regions", []):
        crop_path = reg.get("crop_path")
        if not crop_path or not Path(crop_path).exists():
            continue
        rgba = load_rgba(crop_path)
        grad = analyze_gradient(rgba[:, :, :3])
        br = analyze_border_and_shape(rgba)
        alpha_info = analyze_alpha(rgba)
        shadow_info = (
            analyze_shadow(canvas_rgba, reg["bbox"])
            if canvas_rgba is not None and reg["id"] != "root"
            else None
        )

        fill_type = grad.get("type", "solid")
        if fill_type not in ("solid", "linear_gradient", "radial_gradient"):
            fill_type = "image" if reg["kind"] == "icon_or_badge" else "mixed"

        asset_path = None
        replacement_strategy = "direct_crop"
        if reg["kind"] == "icon_or_badge" or fill_type == "image":
            if mode == "demo":
                dst = assets_dir / f"{reg['id']}.png"
                Image.fromarray(rgba, mode="RGBA").save(dst)
                asset_path = str(dst)
                assets.append({
                    "id": reg["id"],
                    "kind": reg["kind"],
                    "path": asset_path,
                    "bbox": reg["bbox"],
                    "has_transparency": reg.get("has_transparency", False),
                    "replacement_strategy": "direct_crop",
                })
            else:
                replacement_strategy = "svg_or_initials_placeholder"
                assets.append({
                    "id": reg["id"],
                    "kind": reg["kind"],
                    "path": None,
                    "bbox": reg["bbox"],
                    "has_transparency": reg.get("has_transparency", False),
                    "replacement_strategy": replacement_strategy,
                })

        # Associate overlapping OCR text if this is a leaf or small region
        matched_typo = None
        bx = reg["bbox"]
        for t in typo_map:
            tb = t["bbox"]
            if (
                tb["x"] >= bx["x"] - 4
                and tb["y"] >= bx["y"] - 4
                and tb["x"] + tb["width"] <= bx["x"] + bx["width"] + 4
                and tb["y"] + tb["height"] <= bx["y"] + bx["height"] + 4
            ):
                matched_typo = t
                break

        mean_alpha = float(np.mean(rgba[:, :, 3]) / 255.0)
        elements.append({
            "id": reg["id"],
            "parent_id": reg["parent_id"],
            "kind": reg["kind"],
            "bbox": bx,
            "z_order": reg["z_order"],
            "confidence": reg["confidence"],
            "crop_path": crop_path,
            "visual": {
                "fill_type": fill_type,
                "background_rgba": [int(x) for x in rgba[0, 0]],
                "background_hex": reg.get("background_hex"),
                "foreground_hex": matched_typo["color_hex"] if matched_typo else None,
                "opacity": round(mean_alpha, 3),
                "border": br["border"],
                "border_radius": br["border_radius"],
                "shape": br.get("shape"),
                "gradient": grad if fill_type in ("linear_gradient", "radial_gradient") else None,
                "typography": matched_typo,
                "shadow": shadow_info if (shadow_info and shadow_info.get("has_shadow")) else None,
                "alpha_analysis": alpha_info,
                "asset_path": asset_path,
            },
            "interactive": _infer_interactivity(reg, matched_typo),
        })
        measurements.append({
            "id": reg["id"],
            "parent_id": reg["parent_id"],
            "x": bx["x"],
            "y": bx["y"],
            "width": bx["width"],
            "height": bx["height"],
            "z_order": reg["z_order"],
        })

    canvas = {
        "width": regions_data["image"]["width"],
        "height": regions_data["image"]["height"],
    }
    elements_doc = {"schema_version": "1.0.0", "canvas": canvas, "elements": elements}
    manifest_doc = {"schema_version": "1.0.0", "mode": mode, "canvas": canvas, "assets": assets}
    measurements_doc = {"schema_version": "1.0.0", "canvas": canvas, "measurements": measurements}

    save_json(elements_doc, out / "elements.json")
    save_json(manifest_doc, out / "asset-manifest.json")
    save_json(measurements_doc, out / "measurements.json")
    return {"elements": elements_doc, "manifest": manifest_doc, "measurements": measurements_doc}


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract assets and synthesize element specifications.")
    parser.add_argument("regions_json", help="Path to regions.json")
    parser.add_argument("--out", "-o", default="pixelforge_work", help="Output directory")
    parser.add_argument("--typography", default=None, help="Optional typography.json path")
    parser.add_argument("--mode", choices=["demo", "production", "improve"], default="demo", help="Reconstruction mode")
    args = parser.parse_args()
    res = extract_assets_and_elements(args.regions_json, args.out, args.typography, mode=args.mode)
    print(f"Synthesized {len(res['elements']['elements'])} elements and {len(res['manifest']['assets'])} assets -> {args.out}")


if __name__ == "__main__":
    main()
