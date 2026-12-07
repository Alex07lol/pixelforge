"""Quality Gate & Anti-Gaming Verifier for PixelForge V2."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any


def sha256_file(path: str | Path) -> str:
    """Compute SHA-256 hash of a file for immutable reference verification."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def evaluate_quality_gate(
    comparison_report: dict[str, Any],
    diagnostics_report: dict[str, Any] | None,
    config: dict[str, Any],
    expected_ref_hash: str | None = None,
    reference_path: str | Path | None = None,
) -> dict[str, Any]:
    """Evaluate strict quality thresholds, local defects, and anti-gaming checks."""
    reasons: list[str] = []

    if expected_ref_hash and reference_path and Path(reference_path).exists():
        actual_hash = sha256_file(reference_path)
        if actual_hash != expected_ref_hash:
            return {
                "status": "BLOCKED",
                "reasons": ["Reference image hash changed (anti-gaming safeguard triggered)."],
                "checks": {"reference_immutable": False},
            }

    if not comparison_report.get("dimension_match", False):
        return {
            "status": "FAILED",
            "reasons": ["Canvas dimension mismatch between reference and reconstruction."],
            "checks": {"dimension_match": False},
        }

    m = comparison_report.get("metrics", {})
    th = config.get("verification", {}).get("thresholds", {})

    checks = {
        "dimension_match": True,
        "mae_ok": float(m.get("mae", 999.0)) <= float(th.get("max_mae", 2.0)),
        "ssim_ok": float(m.get("ssim", 0.0)) >= float(th.get("min_ssim", 0.985)),
        "delta_e_ok": float(m.get("delta_e_mean", 999.0)) <= float(th.get("max_delta_e_mean", 1.5)),
        "edge_f1_ok": float(m.get("edge_f1", 0.0)) >= float(th.get("min_edge_f1", 0.95)),
    }

    if not checks["mae_ok"]:
        reasons.append(f"MAE {m.get('mae')} exceeds max_mae {th.get('max_mae')}")
    if not checks["ssim_ok"]:
        reasons.append(f"SSIM {m.get('ssim')} below min_ssim {th.get('min_ssim')}")
    if not checks["delta_e_ok"]:
        reasons.append(f"Delta-E {m.get('delta_e_mean')} exceeds max_delta_e_mean {th.get('max_delta_e_mean')}")
    if not checks["edge_f1_ok"]:
        reasons.append(f"Edge F1 {m.get('edge_f1')} below min_edge_f1 {th.get('min_edge_f1')}")

    # Local defect safeguard: high global SSIM must not hide severe local defects (e.g. missing button)
    severe_local = []
    if diagnostics_report:
        for d in diagnostics_report.get("diagnostics", []):
            if d.get("primary_cause") in ("missing_element", "extra_element"):
                severe_local.append(d["region_id"])
            elif any(item.get("severity") == "critical" for item in d.get("diagnosis", [])):
                severe_local.append(d["region_id"])

    checks["no_severe_local_defects"] = len(severe_local) == 0
    if severe_local:
        reasons.append(f"Severe local defects in regions: {', '.join(severe_local[:5])}")

    status = "PASS" if all(checks.values()) else "NEEDS_REFINEMENT"
    return {
        "status": status,
        "reasons": reasons,
        "checks": checks,
    }
