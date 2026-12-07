"""Recursive Image Decomposer & Region/Element Detector for PixelForge."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

from common import clamp_bbox, create_working_copy, ensure_dir, load_rgba, rgba_to_hex, save_json
from coordinate_mapper import BoundingBox, contains, iou, local_to_global


def _dominant_bg_color(crop_rgba: np.ndarray) -> np.ndarray:
    """Estimate the dominant interior background RGBA of a crop via strided mode sampling."""
    h, w, _ = crop_rgba.shape
    if h < 2 or w < 2:
        return crop_rgba[0, 0]
    step_y = max(1, h // 64)
    step_x = max(1, w // 64)
    sample = crop_rgba[::step_y, ::step_x, :].reshape(-1, 4)
    vals, counts = np.unique(sample, axis=0, return_counts=True)
    return vals[int(np.argmax(counts))]


def _detect_separators(crop_rgba: np.ndarray, min_span: int = 24) -> list[tuple[BoundingBox, float, str]]:
    """Detect thin 1px-3px horizontal or vertical divider lines."""
    h, w, _ = crop_rgba.shape
    rgb = crop_rgba[:, :, :3].astype(np.int16)
    seps: list[tuple[BoundingBox, float, str]] = []

    # Horizontal 1px lines: row differs noticeably from both row-1 and row+1 along a wide span
    if h >= 3 and w >= min_span:
        diff_up = np.max(np.abs(rgb[1:-1] - rgb[:-2]), axis=2) > 12
        diff_dn = np.max(np.abs(rgb[1:-1] - rgb[2:]), axis=2) > 12
        line_mask = diff_up & diff_dn
        row_ratios = np.mean(line_mask, axis=1)
        for ry in np.where(row_ratios > 0.45)[0]:
            xs = np.where(line_mask[ry])[0]
            if len(xs) >= min_span:
                x0, x1 = int(xs[0]), int(xs[-1])
                seps.append((BoundingBox(x0, int(ry) + 1, x1 - x0 + 1, 1), 0.92, "separator"))

    # Vertical 1px lines: col differs noticeably from both col-1 and col+1
    if w >= 3 and h >= min_span:
        diff_lt = np.max(np.abs(rgb[:, 1:-1] - rgb[:, :-2]), axis=2) > 12
        diff_rt = np.max(np.abs(rgb[:, 1:-1] - rgb[:, 2:]), axis=2) > 12
        line_mask = diff_lt & diff_rt
        col_ratios = np.mean(line_mask, axis=0)
        for cx in np.where(col_ratios > 0.45)[0]:
            ys = np.where(line_mask[:, cx])[0]
            if len(ys) >= min_span:
                y0, y1 = int(ys[0]), int(ys[-1])
                seps.append((BoundingBox(int(cx) + 1, y0, 1, y1 - y0 + 1), 0.92, "separator"))

    return seps


def _detect_candidate_boxes(crop_rgba: np.ndarray, min_size: int = 4) -> list[tuple[BoundingBox, float, str]]:
    """Detect distinct sub-regions inside a crop using separators + background-difference contours."""
    h, w, _ = crop_rgba.shape
    if h < min_size * 2 or w < min_size * 2:
        return []

    seps = _detect_separators(crop_rgba, min_span=max(16, min(w, h) // 4))

    rgb = crop_rgba[:, :, :3].astype(np.int16)
    bg = _dominant_bg_color(crop_rgba)[:3].astype(np.int16)

    # Color distance from dominant interior background
    diff = np.max(np.abs(rgb - bg[None, None, :]), axis=2).astype(np.uint8)
    fg_mask = (diff > 10).astype(np.uint8) * 255

    # Remove detected 1px separator pixels from fg_mask so adjacent panels don't merge
    for sbox, _, _ in seps:
        fg_mask[sbox.y : sbox.y2, sbox.x : sbox.x2] = 0

    num_labels, _, stats, _ = cv2.connectedComponentsWithStats(fg_mask, connectivity=8)
    candidates: list[tuple[BoundingBox, float, str]] = list(seps)
    crop_area = h * w

    for label in range(1, num_labels):
        x = int(stats[label, cv2.CC_STAT_LEFT])
        y = int(stats[label, cv2.CC_STAT_TOP])
        bw = int(stats[label, cv2.CC_STAT_WIDTH])
        bh = int(stats[label, cv2.CC_STAT_HEIGHT])
        area = bw * bh

        is_separator = (bh <= 3 and bw >= 12) or (bw <= 3 and bh >= 12)
        if not is_separator and (bw < min_size or bh < min_size):
            continue
        if area >= 0.94 * crop_area and x <= 1 and y <= 1:
            continue

        kind = "separator" if is_separator else _classify_region(crop_rgba[y : y + bh, x : x + bw], bw, bh)
        confidence = min(0.99, 0.72 + 0.25 * min(1.0, float(stats[label, cv2.CC_STAT_AREA]) / max(1, area)))
        candidates.append((BoundingBox(x, y, bw, bh), round(confidence, 3), kind))

    # Deduplicate heavily overlapping boxes, keeping larger/higher-confidence ones
    candidates.sort(key=lambda item: (item[0].area, item[1]), reverse=True)
    kept: list[tuple[BoundingBox, float, str]] = []
    for box, conf, kind in candidates:
        if any(iou(box, k_box) > 0.85 for k_box, _, _ in kept):
            continue
        kept.append((box, conf, kind))

    # Sort top-to-bottom, left-to-right for deterministic z-order / reading order
    kept.sort(key=lambda item: (item[0].y, item[0].x))
    return kept


def _classify_region(patch_rgba: np.ndarray, w: int, h: int) -> str:
    """Heuristically classify a region crop."""
    if (h <= 3 and w >= 12) or (w <= 3 and h >= 12):
        return "separator"
    if w >= 180 and h >= 180:
        return "panel"
    if w <= 48 and h <= 48 and abs(w - h) <= 12:
        return "icon_or_badge"
    if h <= 64 and w >= 60:
        return "button_or_bar"
    return "region"


def _save_crop(rgba: np.ndarray, bbox: BoundingBox, crops_dir: Path, region_id: str) -> str:
    """Save crop PNG from working copy without modifying source array."""
    crop = rgba[bbox.y : bbox.y2, bbox.x : bbox.x2]
    out_path = crops_dir / f"{region_id}.png"
    Image.fromarray(crop, mode="RGBA").save(out_path)
    return str(out_path)


def decompose_image(
    image_path: str | Path,
    output_dir: str | Path,
    max_depth: int = 3,
    min_size: int = 4,
    upscale_factor: float = 2.0,
) -> dict[str, Any]:
    """Recursively decompose a reference image into a hierarchical region tree."""
    src = Path(image_path).resolve()
    out = ensure_dir(output_dir)
    crops_dir = ensure_dir(out / "crops")
    working_copy = create_working_copy(src, out)
    rgba = load_rgba(working_copy)
    img_h, img_w, _ = rgba.shape

    counter = {"n": 0}
    flat_regions: list[dict[str, Any]] = []

    seen_bboxes: set[tuple[int, int, int, int]] = set()

    def next_id(prefix: str) -> str:
        counter["n"] += 1
        return f"{prefix}_{counter['n']:04d}"

    def build_node(
        region_id: str,
        kind: str,
        depth: int,
        global_bbox: BoundingBox,
        local_bbox: BoundingBox,
        parent_id: str | None,
        z_order: int,
        confidence: float,
    ) -> dict[str, Any]:
        seen_bboxes.add((global_bbox.x, global_bbox.y, global_bbox.width, global_bbox.height))
        patch = rgba[global_bbox.y : global_bbox.y2, global_bbox.x : global_bbox.x2]
        bg_rgba = _dominant_bg_color(patch)
        has_trans = bool(np.any(patch[:, :, 3] < 255))
        crop_path = _save_crop(rgba, global_bbox, crops_dir, region_id)

        children: list[dict[str, Any]] = []
        if depth < max_depth and global_bbox.width >= min_size * 2 and global_bbox.height >= min_size * 2:
            # Inspect crop at higher effective scale for small details when depth >= 1
            scale = upscale_factor if depth >= 1 and max(global_bbox.width, global_bbox.height) < 300 else 1.0
            if scale != 1.0:
                inspect_patch = cv2.resize(
                    patch,
                    (max(1, int(round(patch.shape[1] * scale))), max(1, int(round(patch.shape[0] * scale)))),
                    interpolation=cv2.INTER_NEAREST,
                )
            else:
                inspect_patch = patch

            sub_candidates = _detect_candidate_boxes(inspect_patch, min_size=max(2, int(min_size * scale)))
            for idx, (sub_local_scaled, sub_conf, sub_kind) in enumerate(sub_candidates):
                raw_global = local_to_global(sub_local_scaled, global_bbox, scale=scale)
                clamped_dict = clamp_bbox(raw_global.x, raw_global.y, raw_global.width, raw_global.height, img_w, img_h)
                sub_global = BoundingBox.from_dict(clamped_dict)
                if not contains(global_bbox, sub_global, tolerance=1):
                    continue
                # Hierarchy-aware deduplication: skip near-identical parent clones and exact duplicate boxes
                if iou(sub_global, global_bbox) >= 0.88:
                    continue
                box_key = (sub_global.x, sub_global.y, sub_global.width, sub_global.height)
                if box_key in seen_bboxes:
                    continue
                sub_local = BoundingBox(
                    sub_global.x - global_bbox.x,
                    sub_global.y - global_bbox.y,
                    sub_global.width,
                    sub_global.height,
                )
                child_id = next_id("reg")
                child_node = build_node(
                    region_id=child_id,
                    kind=sub_kind,
                    depth=depth + 1,
                    global_bbox=sub_global,
                    local_bbox=sub_local,
                    parent_id=region_id,
                    z_order=z_order + idx + 1,
                    confidence=sub_conf,
                )
                children.append(child_node)

        summary = {
            "id": region_id,
            "kind": kind,
            "depth": depth,
            "bbox": global_bbox.to_dict(),
            "local_bbox": local_bbox.to_dict(),
            "parent_id": parent_id,
            "z_order": z_order,
            "confidence": confidence,
            "crop_path": crop_path,
            "is_leaf": len(children) == 0,
            "has_transparency": has_trans,
            "background_hex": rgba_to_hex(bg_rgba),
        }
        flat_regions.append(summary)
        node = dict(summary)
        node["children"] = children
        return node

    root_bbox = BoundingBox(0, 0, img_w, img_h)
    root_node = build_node(
        region_id="root",
        kind="canvas",
        depth=0,
        global_bbox=root_bbox,
        local_bbox=root_bbox,
        parent_id=None,
        z_order=0,
        confidence=1.0,
    )

    result = {
        "schema_version": "1.0.0",
        "image": {
            "path": str(src),
            "working_copy_path": str(working_copy),
            "width": img_w,
            "height": img_h,
        },
        "root": root_node,
        "flat_regions": flat_regions,
    }
    save_json(result, out / "regions.json")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Recursively decompose a reference UI image into regions.")
    parser.add_argument("image", help="Path to reference image")
    parser.add_argument("--out", "-o", default="pixelforge_work", help="Output directory")
    parser.add_argument("--max-depth", type=int, default=3, help="Maximum recursion depth")
    args = parser.parse_args()
    res = decompose_image(args.image, args.out, max_depth=args.max_depth)
    print(f"Decomposed into {len(res['flat_regions'])} regions -> {Path(args.out) / 'regions.json'}")


if __name__ == "__main__":
    main()
