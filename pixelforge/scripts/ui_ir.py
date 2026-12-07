"""Platform-Independent UI Intermediate Representation (UI-IR v2.2), Validation & Capability Negotiation."""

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


def validate_ui_ir(ui_ir: dict[str, Any]) -> dict[str, Any]:
    """Validate UI-IR structure, types, and required fields; migrate 2.0.0 -> 2.2.0 safely."""
    if not isinstance(ui_ir, dict):
        raise ValueError("UI-IR must be a JSON object.")
    ver = ui_ir.get("schema_version")
    if ver not in ("2.0.0", "2.2.0"):
        raise ValueError(f"Unsupported UI-IR schema_version: {ver!r}")

    canvas = ui_ir.get("canvas")
    if not isinstance(canvas, dict) or int(canvas.get("width", 0)) < 1 or int(canvas.get("height", 0)) < 1:
        raise ValueError("UI-IR canvas must define positive integer width and height.")

    coord = ui_ir.get("coordinate_system")
    if not isinstance(coord, dict) or coord.get("origin") != "top_left":
        raise ValueError("UI-IR coordinate_system.origin must be 'top_left'.")

    elements = ui_ir.get("elements")
    if not isinstance(elements, list):
        raise ValueError("UI-IR elements must be a list.")

    seen_ids: set[str] = set()
    for idx, el in enumerate(elements):
        if not isinstance(el, dict) or not el.get("id"):
            raise ValueError(f"UI-IR element at index {idx} missing 'id'.")
        if el["id"] in seen_ids:
            raise ValueError(f"Duplicate UI-IR element id: {el['id']}")
        seen_ids.add(el["id"])
        bx = el.get("bbox")
        if not isinstance(bx, dict) or int(bx.get("width", 0)) < 1 or int(bx.get("height", 0)) < 1:
            raise ValueError(f"UI-IR element '{el['id']}' has invalid bbox: {bx}")
        if not isinstance(el.get("drawing_primitives"), list):
            raise ValueError(f"UI-IR element '{el['id']}' missing drawing_primitives list.")
    return ui_ir


def negotiate_capabilities(
    ui_ir: dict[str, Any],
    primitive_support: dict[str, str],
) -> dict[str, Any]:
    """Compare primitives used in UI-IR against an adapter's declared primitive support.

    primitive_support maps primitive/effect name -> 'native' | 'custom' | 'approximated' | 'unsupported'.
    """
    required: set[str] = set()
    for el in ui_ir.get("elements", []):
        for prim in el.get("drawing_primitives", []):
            required.add(prim.get("primitive", "unknown"))
        if el.get("gradient"):
            required.add(el["gradient"].get("type", "linear_gradient"))
        if el.get("shadow"):
            required.add("shadow")
        if el.get("corner_radii") and any(v > 0 for v in el["corner_radii"].values()):
            required.add("rounded_rect")
        if el.get("opacity", 1.0) < 0.99:
            required.add("transparency")

    report: dict[str, str] = {}
    limitations: list[str] = []
    for feat in sorted(required):
        level = primitive_support.get(feat, "unsupported")
        report[feat] = level
        if level in ("approximated", "unsupported"):
            limitations.append(f"Feature '{feat}' is {level} by target adapter.")

    return {
        "compatible": all(v != "unsupported" for v in report.values()),
        "feature_support": report,
        "limitations": limitations,
    }


def build_ui_ir(work_dir: str | Path, output_path: str | Path | None = None) -> dict[str, Any]:
    """Build canonical UI-IR v2.2 (ui-ir.json) from PixelForge analysis artifacts."""
    wdir = Path(work_dir)
    meta = load_json(wdir / "image-metadata.json")
    elements_doc = load_json(wdir / "elements.json")

    raw_elements = [e for e in elements_doc.get("elements", []) if e["id"] != "root"]
    children_map: dict[str, list[str]] = {}
    for e in raw_elements:
        pid = e.get("parent_id")
        if pid:
            children_map.setdefault(pid, []).append(e["id"])

    ir_elements: list[dict[str, Any]] = []
    for elem in raw_elements:
        vis = elem.get("visual", {})
        typo = vis.get("typography")
        bx = elem["bbox"]
        radii = vis.get("border_radius") or {"top_left": 0, "top_right": 0, "bottom_right": 0, "bottom_left": 0}
        has_radius = any(v > 0 for v in radii.values())
        shape = vis.get("shape") or ("rounded_rect" if has_radius else "rect")

        primitives: list[dict[str, Any]] = []
        paints: list[dict[str, Any]] = []

        if vis.get("gradient"):
            primitives.append({"primitive": "gradient_rect", "bbox": bx, "gradient": vis["gradient"]})
            paints.append({"type": vis["gradient"].get("type", "linear_gradient"), "gradient": vis["gradient"], "opacity": vis.get("opacity", 1.0)})
        elif vis.get("background_hex"):
            prim_name = "rounded_rect" if has_radius else "fill_rect"
            primitives.append({"primitive": prim_name, "bbox": bx, "color_hex": vis["background_hex"], "corner_radii": radii})
            paints.append({"type": "solid", "color_hex": vis["background_hex"], "opacity": vis.get("opacity", 1.0)})

        if vis.get("border"):
            primitives.append({"primitive": "stroke_rect", "bbox": bx, "border": vis["border"]})

        if vis.get("shadow"):
            primitives.append({"primitive": "shadow", "bbox": bx, "shadow": vis["shadow"]})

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

        interaction_raw = elem.get("interactive") or {"is_interactive": False, "role": "none", "label": None}
        ir_elements.append({
            "id": elem["id"],
            "parent_id": elem.get("parent_id"),
            "children": children_map.get(elem["id"], []),
            "kind": elem.get("kind", "region"),
            "bbox": bx,
            "geometry": {
                "x": bx["x"],
                "y": bx["y"],
                "width": bx["width"],
                "height": bx["height"],
                "shape": shape,
                "corner_radii": radii,
                "rotation_deg": 0.0,
                "scale": [1.0, 1.0],
                "transform_origin": "top_left",
                "anchor": "top_left",
            },
            "z_order": elem.get("z_order", 0),
            "clip_bounds": bx if elem.get("kind") in ("panel", "card") else None,
            "clipping_parent": elem.get("parent_id") if elem.get("parent_id") != "root" else None,
            "opacity": vis.get("opacity", 1.0),
            "solid_color_hex": vis.get("background_hex"),
            "paints": paints,
            "gradient": vis.get("gradient"),
            "font": {
                "family": (typo.get("best_candidate") or {}).get("font") if typo else None,
                "candidates": [c.get("font") for c in typo.get("font_candidates", [])] if typo else [],
                "size_px": typo.get("estimated_font_size_px") if typo else None,
                "line_height_px": typo.get("estimated_line_height_px") if typo else None,
                "alignment": typo.get("estimated_alignment") if typo else None,
                "color_hex": typo.get("color_hex") if typo else None,
                "confidence": typo.get("ocr_confidence") if typo else None,
            } if typo else None,
            "border": vis.get("border"),
            "corner_radii": radii,
            "shadow": vis.get("shadow"),
            "effects": {
                "shadow": vis.get("shadow"),
                "blur_radius_px": float((vis.get("shadow") or {}).get("blur_radius_px", 0.0)),
                "alpha": vis.get("alpha_analysis"),
            },
            "blur_radius_px": float((vis.get("shadow") or {}).get("blur_radius_px", 0.0)),
            "text": typo.get("text") if typo else None,
            "asset_path": vis.get("asset_path"),
            "asset_meta": {
                "width": bx["width"],
                "height": bx["height"],
                "has_transparency": bool(vis.get("opacity", 1.0) < 1.0),
            } if vis.get("asset_path") else None,
            "drawing_primitives": primitives,
            "interaction": interaction_raw,
            "states": {
                "default": {"opacity": vis.get("opacity", 1.0)},
                "hover": {"supported": interaction_raw.get("is_interactive", False)},
                "active": {"supported": interaction_raw.get("is_interactive", False)},
                "focus": {"supported": interaction_raw.get("is_interactive", False)},
            },
            "verification": {
                "source_crop_path": elem.get("crop_path"),
                "bbox_confidence": elem.get("confidence", 0.8),
                "status": "pending",
            },
            "confidence": elem.get("confidence", 0.8),
            "source_crop_path": elem.get("crop_path"),
        })

    ui_ir = {
        "schema_version": "2.2.0",
        "reference": {
            "path": meta.get("original_path", ""),
            "width": meta["width"],
            "height": meta["height"],
            "color_profile": "ICC" if meta.get("has_icc_profile") else "sRGB",
        },
        "canvas": {
            "width": meta["width"],
            "height": meta["height"],
            "physical_width": meta["width"],
            "physical_height": meta["height"],
            "background_hex": meta.get("background", {}).get("primary_hex", "#000000"),
            "color_profile": "ICC" if meta.get("has_icc_profile") else "sRGB",
        },
        "coordinate_system": {
            "origin": "top_left",
            "units": "logical_px",
            "scale_factor": 1.0,
            "device_pixel_ratio": 1.0,
        },
        "elements": ir_elements,
    }

    validate_ui_ir(ui_ir)
    out = Path(output_path) if output_path else (wdir / "ui-ir.json")
    save_json(ui_ir, out)
    return ui_ir


def main() -> None:
    parser = argparse.ArgumentParser(description="Build platform-independent UI-IR v2.2 from PixelForge work dir.")
    parser.add_argument("work_dir", help="Path to PixelForge work directory")
    parser.add_argument("--out", "-o", default=None, help="Output ui-ir.json path")
    args = parser.parse_args()
    ir = build_ui_ir(args.work_dir, args.out)
    print(f"Built UI-IR v{ir['schema_version']} with {len(ir['elements'])} elements ({ir['canvas']['width']}x{ir['canvas']['height']})")


if __name__ == "__main__":
    main()
