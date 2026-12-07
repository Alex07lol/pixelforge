"""Visual Mismatch Classifier & Property-Level Diagnostician for PixelForge."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from common import delta_e_cie76
from gradient_analyzer import analyze_gradient


def _estimate_shift(crop_a_gray: np.ndarray, crop_b_gray: np.ndarray) -> tuple[float, float, float]:
    """Estimate sub-region (dx, dy) displacement using phase correlation when size permits."""
    h, w = crop_a_gray.shape
    if h < 12 or w < 12:
        return 0.0, 0.0, 0.0
    try:
        (dx, dy), response = cv2.phaseCorrelate(
            crop_a_gray.astype(np.float32),
            crop_b_gray.astype(np.float32),
        )
        return float(dx), float(dy), float(response)
    except Exception:
        return 0.0, 0.0, 0.0


def classify_region_mismatch(
    ref_rgb: np.ndarray,
    rec_rgb: np.ndarray,
    region_id: str,
    bbox: dict[str, int],
    element_spec: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Diagnose which visual properties differ inside a faulty region crop."""
    x, y, w, h = int(bbox["x"]), int(bbox["y"]), int(bbox["width"]), int(bbox["height"])
    crop_a = ref_rgb[y : y + h, x : x + w]
    crop_b = rec_rgb[y : y + h, x : x + w]

    if crop_a.size == 0 or crop_b.size == 0:
        return {
            "region_id": region_id,
            "bbox": bbox,
            "primary_cause": "out_of_bounds",
            "diagnosis": [{"property": "dimensions", "status": "mismatch", "severity": "critical"}],
            "recommended_action": "Ensure element lies within canvas bounds.",
        }

    de = delta_e_cie76(crop_a, crop_b)
    mean_de = float(np.mean(de))
    gray_a = cv2.cvtColor(crop_a, cv2.COLOR_RGB2GRAY)
    gray_b = cv2.cvtColor(crop_b, cv2.COLOR_RGB2GRAY)

    edges_a = cv2.Canny(gray_a, 40, 120) > 0
    edges_b = cv2.Canny(gray_b, 40, 120) > 0
    edge_density_a = float(np.mean(edges_a))
    edge_density_b = float(np.mean(edges_b))

    diagnosis: list[dict[str, Any]] = []
    primary_cause = "visual_mismatch"
    recommended_action = "Inspect cropped comparison images and adjust the mismatched CSS/component property."

    # 1. Missing or extra element check
    std_a = float(np.std(gray_a))
    std_b = float(np.std(gray_b))
    if std_a > 12.0 and std_b < 2.5:
        primary_cause = "missing_element"
        diagnosis.append({
            "property": "presence",
            "status": "mismatch",
            "severity": "critical",
            "evidence": f"Reference has visual detail (std={std_a:.1f}) while reconstruction is flat (std={std_b:.1f}).",
        })
        recommended_action = f"Implement missing element '{region_id}' at x={x}, y={y}, width={w}, height={h}."
        return {
            "region_id": region_id,
            "bbox": bbox,
            "primary_cause": primary_cause,
            "diagnosis": diagnosis,
            "recommended_action": recommended_action,
        }
    if std_a < 2.5 and std_b > 12.0:
        primary_cause = "extra_element"
        diagnosis.append({
            "property": "presence",
            "status": "mismatch",
            "severity": "high",
            "evidence": f"Reconstruction renders unexpected detail (std={std_b:.1f}) where reference is flat.",
        })
        recommended_action = f"Remove or reposition unexpected element overlapping x={x}, y={y}, width={w}, height={h}."
        return {
            "region_id": region_id,
            "bbox": bbox,
            "primary_cause": primary_cause,
            "diagnosis": diagnosis,
            "recommended_action": recommended_action,
        }

    # 2. Displacement check
    dx, dy, resp = _estimate_shift(gray_a, gray_b)
    if resp > 0.25 and (abs(dx) >= 0.8 or abs(dy) >= 0.8) and (abs(dx) <= w * 0.4 and abs(dy) <= h * 0.4):
        primary_cause = "element_displacement"
        diagnosis.append({
            "property": "position",
            "status": "mismatch",
            "severity": "high",
            "evidence": f"Estimated offset dx={dx:.1f}px, dy={dy:.1f}px (correlation={resp:.2f}).",
        })
        recommended_action = f"Adjust position of '{region_id}' by dx={-dx:.1f}px, dy={-dy:.1f}px."
    else:
        diagnosis.append({"property": "position", "status": "matched", "severity": "none"})

    # 3. Gradient / background fill check
    grad_a = analyze_gradient(crop_a)
    grad_b = analyze_gradient(crop_b)
    if grad_a.get("type") != grad_b.get("type") and (
        "gradient" in grad_a.get("type", "") or "gradient" in grad_b.get("type", "")
    ):
        if primary_cause == "visual_mismatch":
            primary_cause = "gradient_mismatch"
            recommended_action = f"Replace {grad_b.get('type')} with {grad_a.get('type')} ({grad_a.get('css', '')})."
        diagnosis.append({
            "property": "background_gradient",
            "status": "mismatch",
            "severity": "high",
            "evidence": f"Reference is {grad_a.get('type')} while reconstruction is {grad_b.get('type')}.",
        })
    else:
        # Check solid/mean colour shift
        med_a = np.median(crop_a.reshape(-1, 3), axis=0).astype(np.uint8)
        med_b = np.median(crop_b.reshape(-1, 3), axis=0).astype(np.uint8)
        bg_de = float(delta_e_cie76(med_a.reshape(1, 1, 3), med_b.reshape(1, 1, 3))[0, 0])
        if bg_de > 3.0 or mean_de > 4.0:
            if primary_cause == "visual_mismatch":
                primary_cause = "colour_mismatch"
                recommended_action = f"Update background/foreground colour to match reference (median Delta-E={bg_de:.2f})."
            diagnosis.append({
                "property": "colour",
                "status": "mismatch",
                "severity": "high" if bg_de > 8.0 else "medium",
                "evidence": f"Median colour Delta-E={bg_de:.2f}, region mean Delta-E={mean_de:.2f}.",
            })
        else:
            diagnosis.append({"property": "colour", "status": "matched", "severity": "none"})

    # 4. Typography / border / edge check
    has_typo = bool(element_spec and element_spec.get("visual", {}).get("typography"))
    if has_typo and abs(edge_density_a - edge_density_b) > 0.02:
        if primary_cause == "visual_mismatch":
            primary_cause = "typography_mismatch"
            recommended_action = "Check font-family, font-size, font-weight, and letter-spacing for this text element."
        diagnosis.append({
            "property": "typography",
            "status": "mismatch",
            "severity": "high",
            "evidence": f"Edge density differs (ref={edge_density_a:.3f}, rec={edge_density_b:.3f}).",
        })
    elif (w <= 4 or h <= 4) and mean_de > 3.0:
        primary_cause = "border_or_separator_error"
        diagnosis.append({
            "property": "border",
            "status": "mismatch",
            "severity": "high",
            "evidence": f"Thin border/separator mismatch (mean Delta-E={mean_de:.2f}).",
        })
        recommended_action = "Verify 1px/2px border thickness, colour, and exact coordinates."

    return {
        "region_id": region_id,
        "bbox": bbox,
        "primary_cause": primary_cause,
        "diagnosis": diagnosis,
        "recommended_action": recommended_action,
    }
