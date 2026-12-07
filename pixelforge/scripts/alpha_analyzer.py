"""Transparency & Alpha Compositing Analyzer for PixelForge V2."""

from __future__ import annotations

from typing import Any

import numpy as np


def analyze_alpha(patch_rgba: np.ndarray) -> dict[str, Any]:
    """Analyze per-pixel alpha, antialiased edges, and alpha-gradient behavior."""
    alpha = patch_rgba[:, :, 3].astype(np.float32) / 255.0
    min_a = float(np.min(alpha))
    max_a = float(np.max(alpha))
    mean_a = float(np.mean(alpha))

    translucent_mask = (alpha > 0.02) & (alpha < 0.98)
    translucent_ratio = float(np.mean(translucent_mask))

    has_alpha_gradient = False
    if patch_rgba.shape[0] >= 4 and patch_rgba.shape[1] >= 4:
        row_means = np.mean(alpha, axis=1)
        col_means = np.mean(alpha, axis=0)
        if float(np.ptp(row_means)) > 0.15 or float(np.ptp(col_means)) > 0.15:
            has_alpha_gradient = True

    return {
        "has_transparency": bool(min_a < 0.995),
        "min_alpha": round(min_a, 4),
        "max_alpha": round(max_a, 4),
        "mean_alpha": round(mean_a, 4),
        "translucent_pixel_ratio": round(translucent_ratio, 4),
        "has_alpha_gradient": has_alpha_gradient,
        "uncertainty_note": (
            "Flattened RGB inputs lack an explicit alpha channel; opacity is reported as 1.0 unless RGBA is provided."
            if min_a >= 0.995
            else "Measured directly from RGBA alpha channel."
        ),
    }
