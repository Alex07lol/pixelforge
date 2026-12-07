"""Region Cropper & Local Comparison Visualizer for PixelForge."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

from common import delta_e_cie76, ensure_dir, load_rgb


def crop_region_pair(
    ref_rgb: np.ndarray,
    rec_rgb: np.ndarray,
    bbox: dict[str, int],
    output_dir: str | Path,
    tag: str,
    overlay_alpha: float = 0.5,
) -> dict[str, str]:
    """Extract reference/reconstruction crops and generate local side-by-side, overlay, and heatmap."""
    h, w, _ = ref_rgb.shape
    x = max(0, min(int(bbox["x"]), w - 1))
    y = max(0, min(int(bbox["y"]), h - 1))
    bw = max(1, min(int(bbox["width"]), w - x))
    bh = max(1, min(int(bbox["height"]), h - y))

    crop_a = ref_rgb[y : y + bh, x : x + bw]
    crop_b = rec_rgb[y : y + bh, x : x + bw]

    out = ensure_dir(Path(output_dir) / tag)
    ref_p = out / "ref.png"
    rec_p = out / "rec.png"
    sbs_p = out / "side_by_side.png"
    ov_p = out / "overlay.png"
    hm_p = out / "heatmap.png"

    Image.fromarray(crop_a, mode="RGB").save(ref_p)
    Image.fromarray(crop_b, mode="RGB").save(rec_p)
    Image.fromarray(np.concatenate([crop_a, crop_b], axis=1), mode="RGB").save(sbs_p)

    overlay = np.clip(
        np.round((1.0 - overlay_alpha) * crop_a.astype(np.float32) + overlay_alpha * crop_b.astype(np.float32)),
        0,
        255,
    ).astype(np.uint8)
    Image.fromarray(overlay, mode="RGB").save(ov_p)

    de = delta_e_cie76(crop_a, crop_b)
    norm = np.clip((de / 50.0) * 255.0, 0, 255).astype(np.uint8)
    heat_rgb = cv2.cvtColor(cv2.applyColorMap(norm, cv2.COLORMAP_TURBO), cv2.COLOR_BGR2RGB)
    Image.fromarray(heat_rgb, mode="RGB").save(hm_p)

    return {
        "ref_crop": str(ref_p),
        "rec_crop": str(rec_p),
        "side_by_side": str(sbs_p),
        "overlay": str(ov_p),
        "heatmap": str(hm_p),
    }


def crop_from_paths(
    reference_path: str | Path,
    reconstruction_path: str | Path,
    bbox: dict[str, int],
    output_dir: str | Path,
    tag: str,
) -> dict[str, Any]:
    """Convenience wrapper accepting image paths."""
    ref_rgb = load_rgb(reference_path)
    rec_rgb = load_rgb(reconstruction_path)
    if ref_rgb.shape != rec_rgb.shape:
        raise ValueError(f"Dimension mismatch: {ref_rgb.shape[:2]} vs {rec_rgb.shape[:2]}")
    return crop_region_pair(ref_rgb, rec_rgb, bbox, output_dir, tag)
