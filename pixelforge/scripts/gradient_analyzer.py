"""Gradient Recognition Engine for PixelForge."""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from typing import Any

import numpy as np

from common import delta_e_cie76, load_rgba, load_json, rgb_to_hex, save_json


def _render_linear_gradient(
    width: int,
    height: int,
    angle_deg: float,
    stops: list[dict[str, Any]],
) -> np.ndarray:
    """Render a linear gradient of size (height, width, 3) from CSS-like angle and stops."""
    rad = math.radians(angle_deg)
    # CSS linear-gradient angle: 0deg = bottom->top, 90deg = left->right, 180deg = top->bottom
    dx = math.sin(rad)
    dy = -math.cos(rad)

    xs = np.linspace(-0.5, 0.5, width, dtype=np.float32) if width > 1 else np.array([0.0], dtype=np.float32)
    ys = np.linspace(-0.5, 0.5, height, dtype=np.float32) if height > 1 else np.array([0.0], dtype=np.float32)
    grid_x, grid_y = np.meshgrid(xs, ys)

    proj = grid_x * dx + grid_y * dy
    p_min, p_max = float(proj.min()), float(proj.max())
    if p_max - p_min < 1e-6:
        t = np.zeros_like(proj)
    else:
        t = (proj - p_min) / (p_max - p_min)

    stop_pos = np.array([s["position"] for s in stops], dtype=np.float32)
    stop_rgb = np.array([s["rgb"] for s in stops], dtype=np.float32)

    out = np.zeros((height, width, 3), dtype=np.float32)
    for ch in range(3):
        out[:, :, ch] = np.interp(t, stop_pos, stop_rgb[:, ch])
    return np.clip(np.round(out), 0, 255).astype(np.uint8)


def _render_radial_gradient(
    width: int,
    height: int,
    center_xy: tuple[float, float],
    stops: list[dict[str, Any]],
) -> np.ndarray:
    """Render a radial gradient from normalized center (cx, cy) in [0, 1]."""
    cx = center_xy[0] * max(1, width - 1)
    cy = center_xy[1] * max(1, height - 1)
    xs = np.arange(width, dtype=np.float32)
    ys = np.arange(height, dtype=np.float32)
    grid_x, grid_y = np.meshgrid(xs, ys)
    dist = np.sqrt((grid_x - cx) ** 2 + (grid_y - cy) ** 2)
    max_r = max(1e-6, float(np.max(dist)))
    t = np.clip(dist / max_r, 0.0, 1.0)

    stop_pos = np.array([s["position"] for s in stops], dtype=np.float32)
    stop_rgb = np.array([s["rgb"] for s in stops], dtype=np.float32)

    out = np.zeros((height, width, 3), dtype=np.float32)
    for ch in range(3):
        out[:, :, ch] = np.interp(t, stop_pos, stop_rgb[:, ch])
    return np.clip(np.round(out), 0, 255).astype(np.uint8)


def _sample_stops_along_axis(
    rgb: np.ndarray,
    angle_deg: float,
    num_samples: int = 9,
) -> list[dict[str, Any]]:
    """Sample median RGB colours at quantiles along the gradient axis and simplify stops."""
    h, w, _ = rgb.shape
    rad = math.radians(angle_deg)
    dx, dy = math.sin(rad), -math.cos(rad)
    xs = np.linspace(-0.5, 0.5, w, dtype=np.float32) if w > 1 else np.array([0.0], dtype=np.float32)
    ys = np.linspace(-0.5, 0.5, h, dtype=np.float32) if h > 1 else np.array([0.0], dtype=np.float32)
    gx, gy = np.meshgrid(xs, ys)
    proj = gx * dx + gy * dy
    p_min, p_max = float(proj.min()), float(proj.max())
    t = (proj - p_min) / max(1e-6, p_max - p_min)

    edges = np.linspace(0.0, 1.0, num_samples + 1)
    raw_stops: list[dict[str, Any]] = []
    for i in range(num_samples):
        lo, hi = edges[i], edges[i + 1]
        mask = (t >= lo) & (t <= hi if i == num_samples - 1 else t < hi)
        if not np.any(mask):
            continue
        med = np.median(rgb[mask], axis=0)
        c = [int(round(med[0])), int(round(med[1])), int(round(med[2]))]
        pos = 0.0 if i == 0 else (1.0 if i == num_samples - 1 else round((lo + hi) / 2.0, 3))
        raw_stops.append({"position": pos, "rgb": c, "hex": rgb_to_hex(c)})

    if len(raw_stops) <= 2:
        return raw_stops

    # Simplify collinear intermediate stops while keeping endpoints
    simplified = [raw_stops[0]]
    for idx in range(1, len(raw_stops) - 1):
        prev_s = simplified[-1]
        cur_s = raw_stops[idx]
        next_s = raw_stops[-1]
        span = max(1e-6, next_s["position"] - prev_s["position"])
        alpha = (cur_s["position"] - prev_s["position"]) / span
        interp = [
            prev_s["rgb"][c] + alpha * (next_s["rgb"][c] - prev_s["rgb"][c])
            for c in range(3)
        ]
        err = max(abs(cur_s["rgb"][c] - interp[c]) for c in range(3))
        if err > 6.0:
            simplified.append(cur_s)
    simplified.append(raw_stops[-1])
    return simplified


def _format_css_stops(stops: list[dict[str, Any]]) -> str:
    """Format gradient stops for CSS without nested f-string quotes (Python 3.10+ compatible)."""
    parts = []
    for stop in stops:
        pct = int(round(float(stop["position"]) * 100))
        parts.append("{0} {1}%".format(stop["hex"], pct))
    return ", ".join(parts)


def analyze_gradient(rgb: np.ndarray) -> dict[str, Any]:
    """Classify a patch as solid, linear_gradient, or radial_gradient and fit its parameters."""
    h, w, _ = rgb.shape
    if h < 2 or w < 2:
        c = [int(x) for x in rgb[0, 0]]
        return {"type": "solid", "color_hex": rgb_to_hex(c), "rgb": c, "fit_mae": 0.0}

    std_max = float(np.max(np.std(rgb.astype(np.float32), axis=(0, 1))))
    if std_max < 2.5:
        med = np.median(rgb.reshape(-1, 3), axis=0)
        c = [int(round(med[0])), int(round(med[1])), int(round(med[2]))]
        return {"type": "solid", "color_hex": rgb_to_hex(c), "rgb": c, "fit_mae": round(std_max, 3)}

    # Fit linear gradient direction via least-squares on luminance/color channels
    xs = np.linspace(-0.5, 0.5, w, dtype=np.float32)
    ys = np.linspace(-0.5, 0.5, h, dtype=np.float32)
    gx, gy = np.meshgrid(xs, ys)
    A = np.column_stack([gx.ravel(), gy.ravel(), np.ones(h * w, dtype=np.float32)])

    grad_vecs = []
    for ch in range(3):
        coef, _, _, _ = np.linalg.lstsq(A, rgb[:, :, ch].ravel().astype(np.float32), rcond=None)
        grad_vecs.append(coef[:2])
    grad_vecs_arr = np.array(grad_vecs, dtype=np.float32)
    norms = np.linalg.norm(grad_vecs_arr, axis=1)
    dominant_vec = grad_vecs_arr[int(np.argmax(norms))]

    # Convert image-space gradient (dx, dy) to CSS angle (0=up, 90=right, 180=down)
    angle_rad = math.atan2(float(dominant_vec[0]), float(-dominant_vec[1]))
    angle_deg = round((math.degrees(angle_rad) + 360.0) % 360.0, 1)

    linear_stops = _sample_stops_along_axis(rgb, angle_deg)
    linear_render = _render_linear_gradient(w, h, angle_deg, linear_stops)
    linear_mae = float(np.mean(np.abs(rgb.astype(np.float32) - linear_render.astype(np.float32))))
    linear_de = float(np.mean(delta_e_cie76(rgb, linear_render)))

    # Also test radial gradient across candidate centers (center + quadrants)
    best_radial_mae = 1e9
    best_radial_de = 1e9
    best_radial_center = (0.5, 0.5)
    best_radial_stops: list[dict[str, Any]] = []
    corner_pixels = np.array([rgb[0, 0], rgb[0, w - 1], rgb[h - 1, 0], rgb[h - 1, w - 1]], dtype=np.float32)
    edge_rgb = np.median(corner_pixels, axis=0)

    for cx, cy in ((0.5, 0.5), (0.25, 0.25), (0.75, 0.25), (0.25, 0.75), (0.75, 0.75)):
        px = min(w - 1, max(0, int(round(cx * (w - 1)))))
        py = min(h - 1, max(0, int(round(cy * (h - 1)))))
        c_patch = rgb[max(0, py - 2) : min(h, py + 3), max(0, px - 2) : min(w, px + 3)]
        c_rgb = np.median(c_patch, axis=(0, 1))
        cand_stops = [
            {"position": 0.0, "rgb": [int(round(x)) for x in c_rgb], "hex": rgb_to_hex(c_rgb)},
            {"position": 1.0, "rgb": [int(round(x)) for x in edge_rgb], "hex": rgb_to_hex(edge_rgb)},
        ]
        cand_render = _render_radial_gradient(w, h, (cx, cy), cand_stops)
        cand_mae = float(np.mean(np.abs(rgb.astype(np.float32) - cand_render.astype(np.float32))))
        if cand_mae < best_radial_mae:
            best_radial_mae = cand_mae
            best_radial_de = float(np.mean(delta_e_cie76(rgb, cand_render)))
            best_radial_center = (cx, cy)
            best_radial_stops = cand_stops

    if best_radial_mae + 1.5 < linear_mae and best_radial_mae < 18.0:
        cx_pct = int(round(best_radial_center[0] * 100))
        cy_pct = int(round(best_radial_center[1] * 100))
        css = "radial-gradient(circle at {0}% {1}%, {2})".format(
            cx_pct, cy_pct, _format_css_stops(best_radial_stops)
        )
        return {
            "type": "radial_gradient",
            "center": list(best_radial_center),
            "stops": best_radial_stops,
            "css": css,
            "fit_mae": round(best_radial_mae, 3),
            "fit_delta_e": round(best_radial_de, 3),
        }

    if linear_mae < 20.0:
        css = "linear-gradient({0}deg, {1})".format(angle_deg, _format_css_stops(linear_stops))
        return {
            "type": "linear_gradient",
            "angle_deg": angle_deg,
            "stops": linear_stops,
            "css": css,
            "fit_mae": round(linear_mae, 3),
            "fit_delta_e": round(linear_de, 3),
        }

    return {
        "type": "complex_or_textured",
        "linear_candidate_mae": round(linear_mae, 3),
        "radial_candidate_mae": round(best_radial_mae, 3),
    }


def analyze_regions_gradients(regions_json_path: str | Path, output_path: str | Path) -> dict[str, Any]:
    """Analyze gradients across all regions in a regions.json file."""
    regions_data = load_json(regions_json_path)
    results: dict[str, Any] = {"schema_version": "1.0.0", "regions": {}}
    for reg in regions_data.get("flat_regions", []):
        crop_path = reg.get("crop_path")
        if not crop_path or not Path(crop_path).exists():
            continue
        rgba = load_rgba(crop_path)
        results["regions"][reg["id"]] = analyze_gradient(rgba[:, :, :3])
    save_json(results, output_path)
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze colour gradients in a crop or regions.json.")
    parser.add_argument("input", help="Path to crop image or regions.json")
    parser.add_argument("--out", "-o", default="gradients.json", help="Output JSON path")
    args = parser.parse_args()
    in_path = Path(args.input)
    if in_path.suffix.lower() == ".json":
        res = analyze_regions_gradients(in_path, args.out)
        print(f"Analyzed gradients for {len(res['regions'])} regions -> {args.out}")
    else:
        rgba = load_rgba(in_path)
        res = analyze_gradient(rgba[:, :, :3])
        save_json(res, args.out)
        print(f"Gradient type: {res['type']} -> {args.out}")


if __name__ == "__main__":
    main()
