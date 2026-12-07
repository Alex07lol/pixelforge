"""Shadow & Blur Analyzer for PixelForge V2."""

from __future__ import annotations

from typing import Any

import numpy as np

from common import rgb_to_hex


def analyze_shadow(
    canvas_rgba: np.ndarray,
    bbox: dict[str, int],
    margin: int = 16,
) -> dict[str, Any]:
    """Detect outer drop shadow around a region's bounding box by sampling its exterior halo."""
    img_h, img_w, _ = canvas_rgba.shape
    x, y, w, h = int(bbox["x"]), int(bbox["y"]), int(bbox["width"]), int(bbox["height"])

    x0 = max(0, x - margin)
    y0 = max(0, y - margin)
    x1 = min(img_w, x + w + margin)
    y1 = min(img_h, y + h + margin)

    patch = canvas_rgba[y0:y1, x0:x1, :3].astype(np.float32)
    ph, pw, _ = patch.shape
    if ph < 6 or pw < 6:
        return {"has_shadow": False, "uncertainty": "Region too small for exterior shadow sampling."}

    # Outer 2px ring of the expanded patch estimates surrounding backdrop colour
    ring = np.concatenate([
        patch[0, :],
        patch[ph - 1, :],
        patch[:, 0],
        patch[:, pw - 1],
    ], axis=0)
    bg = np.median(ring, axis=0)
    bg_lum = float(0.299 * bg[0] + 0.587 * bg[1] + 0.114 * bg[2])

    # Check bottom and right strips immediately outside the element
    lx, ly = x - x0, y - y0
    strips = {}
    if ly + h + 2 < ph:
        strips["bottom"] = patch[ly + h : min(ph, ly + h + margin), lx : lx + w]
    if lx + w + 2 < pw:
        strips["right"] = patch[ly : ly + h, lx + w : min(pw, lx + w + margin)]
    if ly - 2 > 0:
        strips["top"] = patch[max(0, ly - margin) : ly, lx : lx + w]
    if lx - 2 > 0:
        strips["left"] = patch[ly : ly + h, max(0, lx - margin) : lx]

    side_darken: dict[str, float] = {}
    max_drop = 0.0
    for side, arr in strips.items():
        if arr.size == 0:
            continue
        lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
        drop = max(0.0, bg_lum - float(np.min(lum)))
        side_darken[side] = round(drop, 2)
        if drop > max_drop:
            max_drop = drop

    if max_drop < 8.0:
        return {"has_shadow": False, "side_darkening": side_darken}

    offset_x = 0
    offset_y = 0
    if side_darken.get("right", 0.0) > side_darken.get("left", 0.0) + 4.0:
        offset_x = 2
    elif side_darken.get("left", 0.0) > side_darken.get("right", 0.0) + 4.0:
        offset_x = -2
    if side_darken.get("bottom", 0.0) > side_darken.get("top", 0.0) + 4.0:
        offset_y = 4
    elif side_darken.get("top", 0.0) > side_darken.get("bottom", 0.0) + 4.0:
        offset_y = -4

    est_opacity = round(min(0.85, max_drop / max(1.0, bg_lum)), 2)
    est_blur = max(4, min(24, int(round(max_drop / 3.5))))
    css = f"{offset_x}px {offset_y}px {est_blur}px rgba(0, 0, 0, {est_opacity})"

    return {
        "has_shadow": True,
        "type": "outer_drop_shadow",
        "offset_x_px": offset_x,
        "offset_y_px": offset_y,
        "blur_radius_px": est_blur,
        "opacity_estimate": est_opacity,
        "shadow_color_hex": rgb_to_hex([0, 0, 0]),
        "css": css,
        "side_darkening": side_darken,
        "uncertainty": "Shadow parameters estimated from flattened RGB backdrop darkening.",
    }
