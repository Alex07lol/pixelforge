"""Platform-Independent UI Intermediate Representation (UI-IR) Builder & Coordinate Scaler."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from common import load_json, save_json


def scale_bbox(
    bbox: dict[str, int],
    scale_factor: float = 1.0,
    gui_scale: int = 1,
) -> dict[str, int]:
    """Convert UI-IR logical coordinates into target platform coordinates."""
    eff = float(scale_factor) / float(max(1, gui_scale))
    return {
        "x": int(round(bbox["x"] * eff)),
        "y": int(round(bbox["y"] * eff)),
        "width": max(1, int(round(bbox["width"] * eff))),
        "height": max(1, int(round(bbox["height"] * eff))),
    }


def build_ui_ir(work_dir: str | Path, output_path: str | Path | None = None) -> dict[str, Any]:
    """Build canonical UI-IR (ui-ir.json) from PixelForge analysis artifacts."""
    wdir = Path(work_dir)
    meta = load_json(wdir / "image-metadata.json")
    elements_doc = load_json(wdir / "elements.json")

    ir_elements: list[dict[str, Any]] = []
    for elem in elements_doc.get("elements", []):
        if elem["id"] == "root":
            continue
        vis = elem.get("visual", {})
        typo = vis.get("typography")
        bx = elem["bbox"]

        primitives: list[dict[str, Any]] = []
        if vis.get("gradient"):
            primitives.append({"primitive": "gradient_rect", "bbox": bx, "gradient": vis["gradient"]})
        elif vis.get("background_hex"):
            primitives.append({"primitive": "fill_rect", "bbox": bx, "color_hex": vis["background_hex"]})

        if vis.get("border"):
            primitives.append({"primitive": "stroke_rect", "bbox": bx, "border": vis["border"]})

        if typo and typo.get("text"):
            primitives.append({
                "primitive": "draw_text",
                "bbox": typo.get("bbox", bx),
                "text": typo["text"],
                "color_hex": typo.get("color_hex"),
                "font_size_px": typo.get("estimated_font_size_px"),
            })

        if vis.get("asset_path"):
            primitives.append({"primitive": "draw_image", "bbox": bx, "asset_path": vis["asset_path"]})

        ir_elements.append({
            "id": elem["id"],
            "parent_id": elem.get("parent_id"),
            "kind": elem.get("kind", "region"),
            "bbox": bx,
            "z_order": elem.get("z_order", 0),
            "clip_bounds": bx if elem.get("kind") in ("panel", "card") else None,
            "opacity": vis.get("opacity", 1.0),
            "solid_color_hex": vis.get("background_hex"),
            "gradient": vis.get("gradient"),
            "font": {
                "family": (typo.get("best_candidate") or {}).get("font") if typo else None,
                "size_px": typo.get("estimated_font_size_px") if typo else None,
                "line_height_px": typo.get("estimated_line_height_px") if typo else None,
                "alignment": typo.get("estimated_alignment") if typo else None,
                "color_hex": typo.get("color_hex") if typo else None,
            } if typo else None,
            "border": vis.get("border"),
            "corner_radii": vis.get("border_radius"),
            "shadow": vis.get("shadow"),
            "blur_radius_px": float((vis.get("shadow") or {}).get("blur_radius_px", 0.0)),
            "text": typo.get("text") if typo else None,
            "asset_path": vis.get("asset_path"),
            "drawing_primitives": primitives,
            "interaction": elem.get("interactive") or {"is_interactive": False, "role": "none", "label": None},
            "states": {"default": {"opacity": vis.get("opacity", 1.0)}},
            "confidence": elem.get("confidence", 0.8),
            "source_crop_path": elem.get("crop_path"),
        })

    ui_ir = {
        "schema_version": "2.0.0",
        "reference": {
            "path": meta.get("original_path", ""),
            "width": meta["width"],
            "height": meta["height"],
        },
        "canvas": {
            "width": meta["width"],
            "height": meta["height"],
            "background_hex": meta.get("background", {}).get("primary_hex", "#000000"),
        },
        "coordinate_system": {
            "origin": "top_left",
            "units": "logical_px",
            "scale_factor": 1.0,
        },
        "elements": ir_elements,
    }

    out = Path(output_path) if output_path else (wdir / "ui-ir.json")
    save_json(ui_ir, out)
    return ui_ir


def main() -> None:
    parser = argparse.ArgumentParser(description="Build platform-independent UI-IR from PixelForge work dir.")
    parser.add_argument("work_dir", help="Path to PixelForge work directory")
    parser.add_argument("--out", "-o", default=None, help="Output ui-ir.json path")
    args = parser.parse_args()
    ir = build_ui_ir(args.work_dir, args.out)
    print(f"Built UI-IR with {len(ir['elements'])} elements ({ir['canvas']['width']}x{ir['canvas']['height']})")


if __name__ == "__main__":
    main()
