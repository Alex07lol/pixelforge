"""Unified Pipeline Orchestration for PixelForge V2."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from asset_extractor import extract_assets_and_elements
from common import ensure_dir, load_json, save_json
from component_mapper import build_component_map, build_repair_tasks, locate_repair_target
from difference_heatmap import generate_heatmap
from gradient_analyzer import analyze_regions_gradients
from image_analyzer import analyze_image
from image_decomposer import decompose_image
from layer_comparator import compare_layers
from pipeline.configuration import check_environment, load_config
from pipeline.quality_gate import evaluate_quality_gate, sha256_file
from recursive_verifier import run_recursive_verification
from regression_tracker import init_tracker, record_iteration
from typography_analyzer import analyze_typography
from ui_ir import build_ui_ir


def run_analyze(
    image_path: str | Path,
    work_dir: str | Path,
    mode: str | None = None,
    config_path: str | Path | None = None,
) -> dict[str, Any]:
    """Run full deterministic analysis, recursive decomposition, and property extraction."""
    cfg = load_config(config_path)
    effective_mode = mode or cfg["mode"]
    out = ensure_dir(work_dir)

    env = check_environment()
    if not env["required_ok"]:
        raise RuntimeError(f"Missing required dependencies: {env}")

    ref_hash = sha256_file(image_path)
    meta_res = analyze_image(image_path, out)
    decomp = decompose_image(
        image_path,
        out,
        max_depth=int(cfg["decomposition"]["max_depth"]),
        min_size=int(cfg["decomposition"]["min_region_size_px"]),
        upscale_factor=float(cfg["decomposition"]["upscale_factor"]),
    )
    gradients = analyze_regions_gradients(out / "regions.json", out / "gradients.json")
    typography = analyze_typography(image_path, out / "typography.json")
    elements = extract_assets_and_elements(
        out / "regions.json",
        out,
        typography_json_path=out / "typography.json",
        mode=effective_mode,
    )
    ui_ir_doc = build_ui_ir(out, out / "ui-ir.json")

    tracker_path = out / "reconstruction.json"
    if not tracker_path.exists():
        init_tracker(
            tracker_path,
            meta_res["metadata"]["working_copy_path"],
            meta_res["metadata"]["width"],
            meta_res["metadata"]["height"],
            framework=cfg["project"]["framework"],
            output_dir=str(out),
        )

    manifest = {
        "schema_version": "2.0.0",
        "mode": effective_mode,
        "reference_sha256": ref_hash,
        "width": meta_res["metadata"]["width"],
        "height": meta_res["metadata"]["height"],
        "regions_count": len(decomp["flat_regions"]),
        "text_count": len(typography["text_elements"]),
        "elements_count": len(elements["elements"]["elements"]),
        "ui_ir_elements_count": len(ui_ir_doc["elements"]),
        "gradients_count": len(gradients["regions"]),
    }
    save_json(manifest, out / "pipeline-manifest.json")
    return manifest


def run_verify(
    reference_path: str | Path,
    reconstruction_path: str | Path,
    work_dir: str | Path,
    project_dir: str | Path | None = None,
    config_path: str | Path | None = None,
    tracked_files: list[str | Path] | None = None,
    changes_made: list[str] | None = None,
) -> dict[str, Any]:
    """Run Two-Layer Comparison, recursive mismatch localization, component mapping, and quality gate."""
    cfg = load_config(config_path)
    out = ensure_dir(work_dir)
    regions_json = out / "regions.json"
    elements_json = out / "elements.json"

    comp_map_path = None
    if project_dir and elements_json.exists():
        comp_map_path = out / "component-map.json"
        build_component_map(elements_json, project_dir, comp_map_path)

    cmp_dir = out / "latest_comparison"
    cmp_report = compare_layers(
        reference_path,
        reconstruction_path,
        cmp_dir,
        regions_json_path=regions_json if regions_json.exists() else None,
        overlay_alpha=float(cfg["verification"]["overlay_alpha"]),
    )

    diag_report = run_recursive_verification(
        reference_path,
        reconstruction_path,
        out,
        regions_json_path=regions_json if regions_json.exists() else None,
        elements_json_path=elements_json if elements_json.exists() else None,
        component_map_path=comp_map_path,
        max_depth=int(cfg["decomposition"]["max_depth"]),
        min_region_size=int(cfg["decomposition"]["min_region_size_px"]),
    )

    heatmap_path = out / "latest_heatmap.png"
    if cmp_report.get("dimension_match"):
        generate_heatmap(
            reference_path,
            reconstruction_path,
            heatmap_path,
            regions_to_highlight=cmp_report.get("faulty_regions", []),
        )

    # Attach source-aware repair targets & structured repair-tasks.json
    repair_targets: list[dict[str, Any]] = []
    if comp_map_path and comp_map_path.exists():
        cmap = load_json(comp_map_path)
        for diag in diag_report.get("diagnostics", []):
            repair_targets.append(locate_repair_target(diag, cmap))
        tasks = build_repair_tasks(diag_report, cmap, heatmap_path=heatmap_path)
        save_json({"schema_version": "2.2.0", "tasks": tasks}, out / "repair-tasks.json")

    manifest_path = out / "pipeline-manifest.json"
    expected_hash = load_json(manifest_path).get("reference_sha256") if manifest_path.exists() else None
    gate = evaluate_quality_gate(
        cmp_report,
        diag_report,
        cfg,
        expected_ref_hash=expected_hash,
        reference_path=reference_path,
    )

    tracker_path = out / "reconstruction.json"
    if tracker_path.exists() and cmp_report.get("dimension_match"):
        record_iteration(
            tracker_path,
            reconstruction_path,
            cmp_report["metrics"],
            diff_path=cmp_report.get("visuals", {}).get("pixel_diff_path"),
            heatmap_path=heatmap_path,
            mismatches=cmp_report.get("faulty_regions", []),
            changes_made=changes_made or [],
            tracked_files=tracked_files,
        )

    summary = {
        "quality_gate": gate,
        "metrics": cmp_report.get("metrics", {}),
        "diagnostics_count": len(diag_report.get("diagnostics", [])),
        "repair_targets": repair_targets,
        "heatmap_path": str(heatmap_path) if heatmap_path.exists() else None,
    }
    save_json(summary, out / "verification-summary.json")
    return summary


def run_report(work_dir: str | Path) -> dict[str, Any]:
    """Generate a consolidated final report from work_dir artifacts."""
    out = Path(work_dir)
    tracker = load_json(out / "reconstruction.json") if (out / "reconstruction.json").exists() else {}
    ver_sum = load_json(out / "verification-summary.json") if (out / "verification-summary.json").exists() else {}
    return {
        "work_dir": str(out),
        "reference": tracker.get("reference"),
        "iterations_count": len(tracker.get("iterations", [])),
        "latest_verification": ver_sum,
    }
