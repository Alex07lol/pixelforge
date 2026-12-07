"""Difference Heatmap Generator for PixelForge."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

from common import delta_e_cie76, ensure_dir, load_rgb


def generate_heatmap(
    reference_path: str | Path,
    reconstruction_path: str | Path,
    output_path: str | Path,
    regions_to_highlight: list[dict[str, Any]] | None = None,
    mode: str = "delta_e",
) -> Path:
    """Generate a colour-mapped difference heatmap (CIELAB Delta-E or pixel MAE) with optional bbox overlays."""
    ref_rgb = load_rgb(reference_path)
    rec_rgb = load_rgb(reconstruction_path)
    if ref_rgb.shape != rec_rgb.shape:
        raise ValueError(f"Dimension mismatch: {ref_rgb.shape[:2]} vs {rec_rgb.shape[:2]}")

    if mode == "delta_e":
        diff_map = delta_e_cie76(ref_rgb, rec_rgb)
        norm = np.clip((diff_map / 50.0) * 255.0, 0, 255).astype(np.uint8)
    else:
        diff_map = np.mean(np.abs(ref_rgb.astype(np.float32) - rec_rgb.astype(np.float32)), axis=2)
        norm = np.clip((diff_map / 64.0) * 255.0, 0, 255).astype(np.uint8)

    heat_bgr = cv2.applyColorMap(norm, cv2.COLORMAP_TURBO)
    heat_rgb = cv2.cvtColor(heat_bgr, cv2.COLOR_BGR2RGB)

    # Blend lightly with reference grayscale for spatial context
    gray_ref = cv2.cvtColor(ref_rgb, cv2.COLOR_RGB2GRAY)
    gray_3 = np.stack([gray_ref, gray_ref, gray_ref], axis=2).astype(np.float32)
    blended = np.clip(np.round(0.35 * gray_3 + 0.65 * heat_rgb.astype(np.float32)), 0, 255).astype(np.uint8)

    if regions_to_highlight:
        for reg in regions_to_highlight[:10]:
            bx = reg.get("bbox", reg)
            x, y, w, h = int(bx["x"]), int(bx["y"]), int(bx["width"]), int(bx["height"])
            cv2.rectangle(blended, (x, y), (x + w - 1, y + h - 1), (255, 255, 255), 1)

    out = Path(output_path)
    ensure_dir(out.parent)
    Image.fromarray(blended, mode="RGB").save(out)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate perceptual difference heatmap.")
    parser.add_argument("reference", help="Path to reference image")
    parser.add_argument("reconstruction", help="Path to reconstructed image")
    parser.add_argument("--out", "-o", default="heatmap.png", help="Output heatmap PNG path")
    parser.add_argument("--mode", choices=["delta_e", "mae"], default="delta_e", help="Difference metric")
    args = parser.parse_args()
    out = generate_heatmap(args.reference, args.reconstruction, args.out, mode=args.mode)
    print(f"Saved difference heatmap -> {out}")


if __name__ == "__main__":
    main()
