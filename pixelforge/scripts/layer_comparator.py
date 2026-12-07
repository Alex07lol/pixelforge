"""Two-Layer Visual Comparison Engine for PixelForge."""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

from common import delta_e_cie76, ensure_dir, load_json, load_rgb, save_json


def compute_ssim(img_a: np.ndarray, img_b: np.ndarray) -> float:
    """Compute mean SSIM across RGB channels using an 11x11 Gaussian window."""
    a = img_a.astype(np.float64)
    b = img_b.astype(np.float64)
    c1 = (0.01 * 255) ** 2
    c2 = (0.03 * 255) ** 2

    scores = []
    for ch in range(3):
        x = a[:, :, ch]
        y = b[:, :, ch]
        mu_x = cv2.GaussianBlur(x, (11, 11), 1.5)
        mu_y = cv2.GaussianBlur(y, (11, 11), 1.5)
        mu_x2 = mu_x * mu_x
        mu_y2 = mu_y * mu_y
        mu_xy = mu_x * mu_y

        sigma_x2 = cv2.GaussianBlur(x * x, (11, 11), 1.5) - mu_x2
        sigma_y2 = cv2.GaussianBlur(y * y, (11, 11), 1.5) - mu_y2
        sigma_xy = cv2.GaussianBlur(x * y, (11, 11), 1.5) - mu_xy

        num = (2.0 * mu_xy + c1) * (2.0 * sigma_xy + c2)
        den = (mu_x2 + mu_y2 + c1) * (sigma_x2 + sigma_y2 + c2)
        ssim_map = num / np.where(den == 0, 1.0, den)
        scores.append(float(np.mean(ssim_map)))
    return round(float(np.mean(scores)), 6)


def compute_psnr(img_a: np.ndarray, img_b: np.ndarray) -> float:
    """Compute Peak Signal-to-Noise Ratio in dB."""
    mse = float(np.mean((img_a.astype(np.float64) - img_b.astype(np.float64)) ** 2))
    if mse < 1e-10:
        return 100.0
    return round(10.0 * math.log10((255.0 ** 2) / mse), 3)


def compute_edge_similarity(img_a: np.ndarray, img_b: np.ndarray) -> float:
    """Compute F1 similarity between Canny edge maps (with 1px dilation tolerance)."""
    ga = cv2.cvtColor(img_a, cv2.COLOR_RGB2GRAY)
    gb = cv2.cvtColor(img_b, cv2.COLOR_RGB2GRAY)
    ea = cv2.Canny(ga, 40, 120) > 0
    eb = cv2.Canny(gb, 40, 120) > 0
    if not np.any(ea) and not np.any(eb):
        return 1.0
    if not np.any(ea) or not np.any(eb):
        return 0.0
    kernel = np.ones((3, 3), dtype=np.uint8)
    ea_dil = cv2.dilate(ea.astype(np.uint8), kernel) > 0
    eb_dil = cv2.dilate(eb.astype(np.uint8), kernel) > 0
    precision = float(np.sum(eb & ea_dil)) / float(np.sum(eb))
    recall = float(np.sum(ea & eb_dil)) / float(np.sum(ea))
    if precision + recall == 0:
        return 0.0
    return round((2.0 * precision * recall) / (precision + recall), 4)


def compute_metrics(ref_rgb: np.ndarray, rec_rgb: np.ndarray) -> dict[str, Any]:
    """Compute full suite of pixel, structural, perceptual colour, and edge metrics."""
    abs_diff = np.abs(ref_rgb.astype(np.float32) - rec_rgb.astype(np.float32))
    mae = round(float(np.mean(abs_diff)), 4)
    ssim = compute_ssim(ref_rgb, rec_rgb)
    psnr = compute_psnr(ref_rgb, rec_rgb)
    de = delta_e_cie76(ref_rgb, rec_rgb)
    edge_f1 = compute_edge_similarity(ref_rgb, rec_rgb)
    changed_ratio = round(float(np.mean(np.max(abs_diff, axis=2) > 3.0)), 4)

    return {
        "mae": mae,
        "ssim": ssim,
        "psnr": psnr,
        "delta_e_mean": round(float(np.mean(de)), 4),
        "delta_e_p95": round(float(np.percentile(de, 95)), 4),
        "delta_e_max": round(float(np.max(de)), 4),
        "perceptual_mismatch_ratio": round(float(np.mean(de > 2.3)), 4),
        "edge_f1": edge_f1,
        "changed_pixel_ratio": changed_ratio,
    }


def generate_visual_layers(
    ref_rgb: np.ndarray,
    rec_rgb: np.ndarray,
    output_dir: str | Path,
    overlay_alpha: float = 0.5,
) -> dict[str, str]:
    """Generate side-by-side, opacity overlay, and pixel-difference PNGs."""
    out = ensure_dir(output_dir)
    side_by_side = np.concatenate([ref_rgb, rec_rgb], axis=1)
    overlay = np.clip(
        np.round((1.0 - overlay_alpha) * ref_rgb.astype(np.float32) + overlay_alpha * rec_rgb.astype(np.float32)),
        0,
        255,
    ).astype(np.uint8)
    pixel_diff = np.abs(ref_rgb.astype(np.int16) - rec_rgb.astype(np.int16)).astype(np.uint8)

    sbs_path = out / "side_by_side.png"
    ov_path = out / "overlay.png"
    diff_path = out / "pixel_diff.png"
    edge_path = out / "edge_diff.png"

    ea = cv2.Canny(cv2.cvtColor(ref_rgb, cv2.COLOR_RGB2GRAY), 40, 120)
    eb = cv2.Canny(cv2.cvtColor(rec_rgb, cv2.COLOR_RGB2GRAY), 40, 120)
    # Red = missing reference edges, Green = extra reconstruction edges, White = matched edges
    edge_vis = np.zeros_like(ref_rgb)
    edge_vis[:, :, 0] = ea
    edge_vis[:, :, 1] = eb
    edge_vis[:, :, 2] = cv2.bitwise_and(ea, eb)

    Image.fromarray(side_by_side, mode="RGB").save(sbs_path)
    Image.fromarray(overlay, mode="RGB").save(ov_path)
    Image.fromarray(pixel_diff, mode="RGB").save(diff_path)
    Image.fromarray(edge_vis, mode="RGB").save(edge_path)

    return {
        "side_by_side_path": str(sbs_path),
        "overlay_path": str(ov_path),
        "pixel_diff_path": str(diff_path),
        "edge_diff_path": str(edge_path),
    }


def compare_layers(
    reference_path: str | Path,
    reconstruction_path: str | Path,
    output_dir: str | Path,
    regions_json_path: str | Path | None = None,
    overlay_alpha: float = 0.5,
) -> dict[str, Any]:
    """Compare Layer A (Reference) and Layer B (Reconstruction) without silent resizing."""
    ref_rgb = load_rgb(reference_path)
    rec_rgb = load_rgb(reconstruction_path)
    out = ensure_dir(output_dir)

    ref_h, ref_w, _ = ref_rgb.shape
    rec_h, rec_w, _ = rec_rgb.shape
    if (ref_h, ref_w) != (rec_h, rec_w):
        report = {
            "dimension_match": False,
            "reference_size": {"width": ref_w, "height": ref_h},
            "reconstruction_size": {"width": rec_w, "height": rec_h},
            "error": "Dimension mismatch: Layer A and Layer B must have identical dimensions.",
        }
        save_json(report, out / "comparison-report.json")
        return report

    global_metrics = compute_metrics(ref_rgb, rec_rgb)
    visual_paths = generate_visual_layers(ref_rgb, rec_rgb, out, overlay_alpha=overlay_alpha)

    region_mismatches: list[dict[str, Any]] = []
    seen_boxes: set[tuple[int, int, int, int]] = set()
    if regions_json_path and Path(regions_json_path).exists():
        regions_doc = load_json(regions_json_path)
        for reg in regions_doc.get("flat_regions", []):
            if reg["id"] == "root":
                continue
            bx = reg["bbox"]
            x, y, w, h = bx["x"], bx["y"], bx["width"], bx["height"]
            box_key = (x, y, w, h)
            if box_key in seen_boxes:
                continue
            seen_boxes.add(box_key)
            crop_a = ref_rgb[y : y + h, x : x + w]
            crop_b = rec_rgb[y : y + h, x : x + w]
            if crop_a.size == 0 or crop_b.size == 0:
                continue
            m = compute_metrics(crop_a, crop_b)
            if m["mae"] > 1.0 or m["ssim"] < 0.99:
                region_mismatches.append({
                    "region_id": reg["id"],
                    "kind": reg["kind"],
                    "bbox": bx,
                    "metrics": m,
                })
        region_mismatches.sort(key=lambda r: (r["metrics"]["mae"], -r["metrics"]["ssim"]), reverse=True)

    report = {
        "dimension_match": True,
        "reference_size": {"width": ref_w, "height": ref_h},
        "reconstruction_size": {"width": rec_w, "height": rec_h},
        "metrics": global_metrics,
        "visuals": visual_paths,
        "faulty_regions": region_mismatches[:25],
    }
    save_json(report, out / "comparison-report.json")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare Layer A (Reference) vs Layer B (Reconstruction).")
    parser.add_argument("reference", help="Path to original reference image")
    parser.add_argument("reconstruction", help="Path to reconstructed screenshot")
    parser.add_argument("--out", "-o", default="pixelforge_compare", help="Output directory")
    parser.add_argument("--regions", default=None, help="Optional regions.json for region-level breakdown")
    parser.add_argument("--alpha", type=float, default=0.5, help="Overlay opacity (0..1)")
    args = parser.parse_args()
    res = compare_layers(args.reference, args.reconstruction, args.out, args.regions, overlay_alpha=args.alpha)
    if not res["dimension_match"]:
        print(f"DIMENSION MISMATCH: {res['reference_size']} vs {res['reconstruction_size']}")
    else:
        m = res["metrics"]
        print(f"MAE={m['mae']} | SSIM={m['ssim']} | PSNR={m['psnr']}dB | DeltaE={m['delta_e_mean']}")


if __name__ == "__main__":
    main()
