"""Iteration and Regression Manager for PixelForge."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from common import load_json, save_json


def _is_better(new_metrics: dict[str, Any], best_metrics: dict[str, Any]) -> bool:
    """Determine if new_metrics represents a strict improvement over best_metrics."""
    ssim_delta = float(new_metrics["ssim"]) - float(best_metrics["ssim"])
    mae_delta = float(best_metrics["mae"]) - float(new_metrics["mae"])
    de_delta = float(best_metrics["delta_e_mean"]) - float(new_metrics["delta_e_mean"])
    # Improvement if SSIM increased noticeably OR (SSIM non-worse and MAE/Delta-E dropped)
    if ssim_delta > 0.0005 and mae_delta >= -0.05:
        return True
    if abs(ssim_delta) <= 0.0005 and (mae_delta > 0.05 or de_delta > 0.05):
        return True
    return False


def _is_worse(new_metrics: dict[str, Any], best_metrics: dict[str, Any]) -> bool:
    """Determine if new_metrics regressed compared to best_metrics."""
    ssim_delta = float(new_metrics["ssim"]) - float(best_metrics["ssim"])
    mae_delta = float(new_metrics["mae"]) - float(best_metrics["mae"])
    return ssim_delta < -0.0005 or mae_delta > 0.1


def init_tracker(
    tracker_path: str | Path,
    reference_path: str | Path,
    width: int,
    height: int,
    framework: str = "html_css",
    output_dir: str = ".",
    entry_url: str | None = None,
) -> dict[str, Any]:
    """Initialize a new reconstruction.json iteration tracker."""
    doc = {
        "schema_version": "1.0.0",
        "project": {
            "framework": framework,
            "entry_url": entry_url,
            "output_dir": str(output_dir),
        },
        "reference": {
            "path": str(reference_path),
            "width": int(width),
            "height": int(height),
        },
        "components": [],
        "iterations": [],
    }
    save_json(doc, tracker_path)
    return doc


def record_iteration(
    tracker_path: str | Path,
    screenshot_path: str | Path,
    metrics: dict[str, Any],
    diff_path: str | Path | None = None,
    heatmap_path: str | Path | None = None,
    mismatches: list[dict[str, Any]] | None = None,
    changes_made: list[str] | None = None,
) -> dict[str, Any]:
    """Record a reconstruction iteration and evaluate improvement vs regression against best."""
    doc = load_json(tracker_path)
    iterations = doc.get("iterations", [])

    active_iters = [it for it in iterations if it.get("status") != "reverted"]
    if not active_iters:
        status = "baseline"
    else:
        best = max(active_iters, key=lambda it: (it["metrics"]["ssim"], -it["metrics"]["mae"]))
        if _is_better(metrics, best["metrics"]):
            status = "improved"
        elif _is_worse(metrics, best["metrics"]):
            status = "regressed"
        else:
            status = "unchanged"

    entry = {
        "iteration": len(iterations) + 1,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "screenshot_path": str(screenshot_path),
        "diff_path": str(diff_path) if diff_path else None,
        "heatmap_path": str(heatmap_path) if heatmap_path else None,
        "metrics": metrics,
        "mismatches": mismatches or [],
        "changes_made": changes_made or [],
        "status": status,
    }
    iterations.append(entry)
    doc["iterations"] = iterations
    save_json(doc, tracker_path)
    return entry


def mark_reverted(tracker_path: str | Path, iteration_num: int) -> dict[str, Any]:
    """Mark a regressed iteration as reverted."""
    doc = load_json(tracker_path)
    for it in doc.get("iterations", []):
        if it["iteration"] == iteration_num:
            it["status"] = "reverted"
            save_json(doc, tracker_path)
            return it
    raise ValueError(f"Iteration {iteration_num} not found in {tracker_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage PixelForge reconstruction iterations and regressions.")
    parser.add_argument("tracker", help="Path to reconstruction.json")
    parser.add_argument("--report", help="Path to comparison-report.json to record")
    parser.add_argument("--screenshot", help="Path to iteration screenshot")
    parser.add_argument("--heatmap", default=None, help="Path to iteration heatmap")
    parser.add_argument("--change", action="append", default=[], help="Description of change made")
    args = parser.parse_args()

    if args.report and args.screenshot:
        comp = load_json(args.report)
        entry = record_iteration(
            args.tracker,
            args.screenshot,
            comp["metrics"],
            diff_path=comp.get("visuals", {}).get("pixel_diff_path"),
            heatmap_path=args.heatmap,
            mismatches=comp.get("faulty_regions", []),
            changes_made=args.change,
        )
        print(f"Iteration #{entry['iteration']} recorded: status={entry['status']} SSIM={entry['metrics']['ssim']}")
    else:
        doc = load_json(args.tracker)
        print(f"Tracker has {len(doc.get('iterations', []))} iterations.")


if __name__ == "__main__":
    main()
