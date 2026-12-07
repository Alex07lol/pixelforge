"""Reference Image Analyzer & Metadata/Colour Extractor for PixelForge."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

from common import (
    create_working_copy,
    ensure_dir,
    load_rgba,
    rgb_to_hex,
    rgb_to_lab,
    rgba_to_hex,
    save_json,
)


def extract_dominant_colors(rgb: np.ndarray, k: int = 8, sample_limit: int = 40000) -> list[dict[str, Any]]:
    """Extract dominant colours using k-means clustering on sampled pixels."""
    h, w, _ = rgb.shape
    pixels = rgb.reshape(-1, 3)
    if len(pixels) > sample_limit:
        step = max(1, len(pixels) // sample_limit)
        pixels = pixels[::step]

    unique_colors = np.unique(pixels, axis=0)
    k_eff = min(k, len(unique_colors))
    if k_eff <= 1:
        c = unique_colors[0] if len(unique_colors) else np.array([0, 0, 0], dtype=np.uint8)
        lab = rgb_to_lab(c.reshape(1, 1, 3))[0, 0]
        return [{
            "rgb": [int(c[0]), int(c[1]), int(c[2])],
            "hex": rgb_to_hex(c),
            "lab": [round(float(lab[0]), 2), round(float(lab[1]), 2), round(float(lab[2]), 2)],
            "proportion": 1.0,
        }]

    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 25, 0.5)
    _, labels, centers = cv2.kmeans(
        pixels.astype(np.float32),
        k_eff,
        None,
        criteria,
        3,
        cv2.KMEANS_PP_CENTERS,
    )
    counts = np.bincount(labels.flatten(), minlength=k_eff)
    total = float(counts.sum())
    order = np.argsort(-counts)

    results: list[dict[str, Any]] = []
    for idx in order:
        c = np.clip(np.round(centers[idx]), 0, 255).astype(np.uint8)
        lab = rgb_to_lab(c.reshape(1, 1, 3))[0, 0]
        results.append({
            "rgb": [int(c[0]), int(c[1]), int(c[2])],
            "hex": rgb_to_hex(c),
            "lab": [round(float(lab[0]), 2), round(float(lab[1]), 2), round(float(lab[2]), 2)],
            "proportion": round(float(counts[idx] / total), 4),
        })
    return results


def analyze_background(rgba: np.ndarray) -> dict[str, Any]:
    """Inspect border and corner pixels to characterize the canvas background."""
    h, w, _ = rgba.shape
    border_pixels = np.concatenate([
        rgba[0, :, :],
        rgba[h - 1, :, :],
        rgba[:, 0, :],
        rgba[:, w - 1, :],
    ], axis=0)
    rgb_border = border_pixels[:, :3]
    std_per_channel = np.std(rgb_border.astype(np.float32), axis=0)
    max_std = float(np.max(std_per_channel))

    vals, counts = np.unique(border_pixels, axis=0, return_counts=True)
    mode_rgba = vals[int(np.argmax(counts))]

    if max_std < 2.0:
        bg_type = "solid"
    elif max_std < 35.0:
        bg_type = "gradient_or_subtle"
    else:
        bg_type = "complex_or_split"

    return {
        "type": bg_type,
        "primary_rgba": [int(x) for x in mode_rgba],
        "primary_hex": rgba_to_hex(mode_rgba),
        "border_channel_std": [round(float(x), 2) for x in std_per_channel],
    }


def analyze_layout_structure(rgb: np.ndarray) -> dict[str, Any]:
    """Estimate coarse layout structure (horizontal/vertical bands) from edge/variance projections."""
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    row_diff = np.mean(np.abs(np.diff(gray, axis=1)), axis=1)
    col_diff = np.mean(np.abs(np.diff(gray, axis=0)), axis=0)

    h, w = gray.shape
    # Detect strong horizontal and vertical structural dividers
    gx = np.abs(cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3))
    gy = np.abs(cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3))
    col_energy = np.mean(gx, axis=0)
    row_energy = np.mean(gy, axis=1)

    v_splits = [int(x) for x in np.where(col_energy > max(20.0, float(np.percentile(col_energy, 97))))[0]]
    h_splits = [int(y) for y in np.where(row_energy > max(20.0, float(np.percentile(row_energy, 97))))[0]]

    return {
        "aspect_ratio": round(w / float(h), 4),
        "orientation": "landscape" if w >= h else "portrait",
        "vertical_divider_candidates": v_splits[:20],
        "horizontal_divider_candidates": h_splits[:20],
        "mean_row_activity": round(float(np.mean(row_diff)), 2),
        "mean_col_activity": round(float(np.mean(col_diff)), 2),
    }


def analyze_image(image_path: str | Path, output_dir: str | Path) -> dict[str, Any]:
    """Run full reference image analysis without modifying the original image."""
    src = Path(image_path).resolve()
    out = ensure_dir(output_dir)
    working_copy = create_working_copy(src, out)

    with Image.open(working_copy) as img:
        width, height = img.size
        img_format = img.format
        color_mode = img.mode
        info = dict(img.info)
        dpi = info.get("dpi")
        icc_profile = info.get("icc_profile")

    rgba = load_rgba(working_copy)
    alpha = rgba[:, :, 3]
    has_alpha = bool("A" in color_mode or np.any(alpha < 255))
    transparent_ratio = float(np.mean(alpha < 255))

    rgb = rgba[:, :, :3]
    dominant_colors = extract_dominant_colors(rgb, k=10)
    background = analyze_background(rgba)
    layout = analyze_layout_structure(rgb)

    metadata = {
        "original_path": str(src),
        "working_copy_path": str(working_copy),
        "width": width,
        "height": height,
        "format": img_format,
        "color_mode": color_mode,
        "alpha": {
            "has_alpha_channel": "A" in color_mode,
            "has_translucent_pixels": has_alpha,
            "min_alpha": int(np.min(alpha)),
            "max_alpha": int(np.max(alpha)),
            "transparent_pixel_ratio": round(transparent_ratio, 4),
        },
        "pixel_density_dpi": [float(d) for d in dpi] if isinstance(dpi, (tuple, list)) else None,
        "has_icc_profile": icc_profile is not None,
        "icc_profile_bytes": len(icc_profile) if isinstance(icc_profile, (bytes, bytearray)) else 0,
        "background": background,
        "layout_summary": layout,
    }

    palette = {
        "canvas": {"width": width, "height": height},
        "background": background,
        "dominant_colors": dominant_colors,
    }

    save_json(metadata, out / "image-metadata.json")
    save_json(palette, out / "colour-palette.json")
    return {"metadata": metadata, "palette": palette}


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze a reference UI image without modifying it.")
    parser.add_argument("image", help="Path to reference image")
    parser.add_argument("--out", "-o", default="pixelforge_work", help="Output directory for artifacts")
    args = parser.parse_args()
    result = analyze_image(args.image, args.out)
    meta = result["metadata"]
    print(f"Analyzed {meta['width']}x{meta['height']} ({meta['format']}, {meta['color_mode']}) -> {args.out}")


if __name__ == "__main__":
    main()
