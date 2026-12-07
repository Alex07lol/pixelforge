"""Spatial Mismatch Localizer using perceptual difference clustering."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from common import delta_e_cie76
from coordinate_mapper import BoundingBox, iou


def localize_mismatch_clusters(
    ref_rgb: np.ndarray,
    rec_rgb: np.ndarray,
    regions: list[dict[str, Any]] | None = None,
    delta_e_threshold: float = 3.5,
    min_cluster_area: int = 8,
    merge_distance: int = 5,
) -> list[dict[str, Any]]:
    """Detect spatial mismatch clusters from CIELAB Delta-E and map them to known regions."""
    if ref_rgb.shape != rec_rgb.shape:
        raise ValueError("Reference and reconstruction must have identical dimensions.")

    de = delta_e_cie76(ref_rgb, rec_rgb)
    mask = (de > delta_e_threshold).astype(np.uint8) * 255

    # Remove isolated 1px speckles while preserving 1px lines/borders
    if merge_distance > 1:
        k_close = cv2.getStructuringElement(cv2.MORPH_RECT, (merge_distance, merge_distance))
        clustered = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k_close, iterations=1)
    else:
        clustered = mask

    num_labels, _, stats, _ = cv2.connectedComponentsWithStats(clustered, connectivity=8)
    clusters: list[dict[str, Any]] = []

    valid_regions = [r for r in (regions or []) if r.get("id") != "root"]

    for label in range(1, num_labels):
        x = int(stats[label, cv2.CC_STAT_LEFT])
        y = int(stats[label, cv2.CC_STAT_TOP])
        w = int(stats[label, cv2.CC_STAT_WIDTH])
        h = int(stats[label, cv2.CC_STAT_HEIGHT])
        area = int(stats[label, cv2.CC_STAT_AREA])
        is_thin_line = (w <= 3 and h >= 12) or (h <= 3 and w >= 12)
        if area < min_cluster_area and not is_thin_line:
            continue

        c_box = BoundingBox(x, y, w, h)
        mean_de = float(np.mean(de[y : y + h, x : x + w]))

        # Map cluster to best matching reference region (prefer tightest containing/overlapping region)
        best_reg = None
        best_score = 0.0
        for reg in valid_regions:
            r_box = BoundingBox.from_dict(reg["bbox"])
            overlap = iou(c_box, r_box)
            # Also check containment inside a larger region
            ix1 = max(c_box.x, r_box.x)
            iy1 = max(c_box.y, r_box.y)
            ix2 = min(c_box.x2, r_box.x2)
            iy2 = min(c_box.y2, r_box.y2)
            inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
            contain_ratio = inter / float(max(1, c_box.area))
            score = overlap * 0.7 + contain_ratio * 0.3
            if inter > 0 and score > best_score:
                best_score = score
                best_reg = reg

        clusters.append({
            "cluster_id": f"mismatch_{len(clusters) + 1:04d}",
            "bbox": c_box.to_dict(),
            "area": area,
            "mean_delta_e": round(mean_de, 3),
            "mapped_region_id": best_reg["id"] if best_reg else None,
            "unassigned": best_reg is None,
        })

    clusters.sort(key=lambda c: (c["mean_delta_e"] * c["area"]), reverse=True)
    return clusters
