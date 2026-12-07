"""Border, Corner Radius & Shape Analyzer for PixelForge V2."""

from __future__ import annotations

from typing import Any

import numpy as np

from common import rgba_to_hex


def analyze_border_and_shape(patch_rgba: np.ndarray) -> dict[str, Any]:
    """Detect per-side border thickness, colour, individual corner radii, and circular/pill shape."""
    h, w, _ = patch_rgba.shape
    default_radii = {"top_left": 0, "top_right": 0, "bottom_right": 0, "bottom_left": 0}
    if h < 4 or w < 4:
        return {"border": None, "border_radius": default_radii, "shape": "tiny_or_separator"}

    rgb = patch_rgba[:, :, :3].astype(np.int16)
    cy0, cy1 = max(1, h // 4), max(2, 3 * h // 4)
    cx0, cx1 = max(1, w // 4), max(2, 3 * w // 4)
    center = np.median(rgb[cy0:cy1, cx0:cx1], axis=(0, 1))

    def _side_thickness(strip: np.ndarray) -> tuple[int, str | None]:
        # strip is ordered from outer edge inward, shape (N, M, 3)
        outer = np.median(strip[0], axis=0)
        if float(np.max(np.abs(outer - center))) <= 15.0:
            return 0, None
        thick = 0
        for idx in range(min(8, strip.shape[0])):
            med = np.median(strip[idx], axis=0)
            if float(np.max(np.abs(med - outer))) < 12.0:
                thick += 1
            else:
                break
        if thick == 0:
            return 0, None
        return thick, rgba_to_hex([int(round(v)) for v in outer] + [255])

    t_top, c_top = _side_thickness(rgb[:, cx0:cx1])
    t_bot, c_bot = _side_thickness(rgb[::-1, cx0:cx1])
    t_left, c_left = _side_thickness(np.transpose(rgb[cy0:cy1, :], (1, 0, 2)))
    t_right, c_right = _side_thickness(np.transpose(rgb[cy0:cy1, ::-1], (1, 0, 2)))

    border_info = None
    if max(t_top, t_bot, t_left, t_right) > 0:
        border_info = {
            "thickness": max(t_top, t_bot, t_left, t_right),
            "per_side": {"top": t_top, "right": t_right, "bottom": t_bot, "left": t_left},
            "color_hex": c_top or c_left or c_right or c_bot,
        }

    def _corner_radius(corner: np.ndarray) -> int:
        c0 = corner[0, 0].astype(np.int16)
        matches = np.all(np.abs(corner.astype(np.int16) - c0) < 12, axis=2)
        diag = 0
        for d in range(min(corner.shape[0], corner.shape[1])):
            if matches[d, 0] and matches[0, d]:
                diag = d + 1
            else:
                break
        return max(0, diag - 1)

    cs = min(20, h // 3, w // 3)
    radii = default_radii
    if cs >= 3:
        radii = {
            "top_left": _corner_radius(patch_rgba[:cs, :cs, :3]),
            "top_right": _corner_radius(np.fliplr(patch_rgba[:cs, -cs:, :3])),
            "bottom_right": _corner_radius(np.flipud(np.fliplr(patch_rgba[-cs:, -cs:, :3]))),
            "bottom_left": _corner_radius(np.flipud(patch_rgba[-cs:, :cs, :3])),
        }

    min_rad = min(radii.values())
    if abs(w - h) <= 2 and min_rad >= max(3, min(w, h) // 3):
        shape = "circle"
    elif min_rad >= max(3, min(w, h) // 3):
        shape = "pill"
    elif max(radii.values()) > 0:
        shape = "rounded_rect"
    else:
        shape = "rect"

    return {"border": border_info, "border_radius": radii, "shape": shape}
