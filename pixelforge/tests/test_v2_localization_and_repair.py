"""Comprehensive PixelForge V2 tests: localization, component mapping, rollback, analyzers, and pipeline."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from alpha_analyzer import analyze_alpha
from border_analyzer import analyze_border_and_shape
from common import load_rgba, load_rgb
from component_mapper import build_component_map, detect_framework, locate_repair_target
from coordinate_mapper import BoundingBox, chain_local_to_global
from fixtures.generate_fixtures import (
    make_flat_ui_640x480,
    make_gradient_ui,
    make_overlapping_transparency_shadow_ui,
    make_typography_ui,
)
from gradient_analyzer import _format_css_stops, analyze_gradient
from image_decomposer import decompose_image
from layer_comparator import compare_layers
from pipeline.configuration import check_environment, load_config, validate_config
from pipeline.orchestration import run_analyze, run_report, run_verify
from pipeline.quality_gate import evaluate_quality_gate, sha256_file
from recursive_verifier import run_recursive_verification
from regression_tracker import init_tracker, record_iteration, rollback_to_best
from shadow_analyzer import analyze_shadow


def test_gradient_css_formatting_has_no_nested_quotes() -> None:
    stops = [{"position": 0.0, "hex": "#112233"}, {"position": 1.0, "hex": "#AABBCC"}]
    assert _format_css_stops(stops) == "#112233 0%, #AABBCC 100%"


def test_coordinate_chain_no_cumulative_drift() -> None:
    chain = [
        (BoundingBox(100, 50, 300, 300), 1.0),
        (BoundingBox(120, 70, 100, 100), 2.0),
    ]
    res = chain_local_to_global(BoundingBox(10, 12, 20, 16), chain)
    assert res == BoundingBox(225, 126, 10, 8)


def test_decomposer_eliminates_duplicate_bounding_boxes(tmp_path: Path) -> None:
    ref = make_flat_ui_640x480(tmp_path / "ref.png")
    res = decompose_image(ref, tmp_path / "work", max_depth=3)
    boxes = [
        (r["bbox"]["x"], r["bbox"]["y"], r["bbox"]["width"], r["bbox"]["height"])
        for r in res["flat_regions"]
    ]
    assert len(boxes) == len(set(boxes))


def test_shadow_alpha_and_border_analyzers(tmp_path: Path) -> None:
    img_path = make_overlapping_transparency_shadow_ui(tmp_path / "overlap.png")
    rgba = load_rgba(img_path)
    semi_rgba = np.full((20, 20, 4), [37, 99, 235, 180], dtype=np.uint8)
    assert analyze_alpha(semi_rgba)["has_transparency"] is True
    assert analyze_alpha(rgba)["has_transparency"] is False

    shadow_res = analyze_shadow(rgba, {"x": 50, "y": 50, "width": 180, "height": 160})
    assert shadow_res["has_shadow"] is True

    flat = load_rgba(make_flat_ui_640x480(tmp_path / "flat.png", border_radius=12))
    card_crop = flat[100:321, 200:581]
    br = analyze_border_and_shape(card_crop)
    assert br["border"] is not None
    assert br["border"]["thickness"] >= 1
    assert br["shape"] == "rounded_rect"


def test_recursive_localization_diagnoses_controlled_errors(tmp_path: Path) -> None:
    ref = make_flat_ui_640x480(tmp_path / "ref.png")
    work = tmp_path / "work"
    decompose_image(ref, work, max_depth=2)

    # Shifted button by 3px
    shifted = make_flat_ui_640x480(tmp_path / "shifted.png", shift_button_x=3)
    diag_shift = run_recursive_verification(
        ref, shifted, tmp_path / "diag_shift", regions_json_path=work / "regions.json"
    )
    assert diag_shift["dimension_match"] is True
    assert len(diag_shift["clusters"]) >= 1
    assert len(diag_shift["diagnostics"]) >= 1
    first = diag_shift["diagnostics"][0]
    assert Path(first["crops"]["side_by_side"]).exists()
    assert Path(first["crops"]["heatmap"]).exists()

    # Missing small badge
    missing = make_flat_ui_640x480(tmp_path / "missing.png", remove_badge=True)
    diag_missing = run_recursive_verification(
        ref, missing, tmp_path / "diag_missing", regions_json_path=work / "regions.json"
    )
    causes = {d["primary_cause"] for d in diag_missing["diagnostics"]}
    assert "missing_element" in causes or len(diag_missing["clusters"]) >= 1

    # Extra element
    extra_img = Image.open(ref).convert("RGB")
    ImageDraw.Draw(extra_img).rectangle([40, 40, 100, 90], fill=(255, 0, 128))
    extra_path = tmp_path / "extra.png"
    extra_img.save(extra_path)
    diag_extra = run_recursive_verification(
        ref, extra_path, tmp_path / "diag_extra", regions_json_path=work / "regions.json"
    )
    assert len(diag_extra["clusters"]) >= 1


def test_component_mapper_and_source_aware_diagnosis(tmp_path: Path) -> None:
    proj = tmp_path / "proj"
    proj.mkdir()
    html = proj / "index.html"
    html.write_text('<button data-pf-id="reg_0001" class="primary-btn">Sign In</button>', encoding="utf-8")

    elements_doc = {
        "schema_version": "1.0.0",
        "canvas": {"width": 640, "height": 480},
        "elements": [
            {
                "id": "reg_0001",
                "parent_id": "root",
                "bbox": {"x": 230, "y": 240, "width": 140, "height": 44},
                "z_order": 1,
                "visual": {"background_hex": "#2563EB"},
            },
            {
                "id": "reg_unmapped",
                "parent_id": "root",
                "bbox": {"x": 10, "y": 10, "width": 20, "height": 20},
                "z_order": 2,
                "visual": {"background_hex": "#FFFFFF"},
            },
        ],
    }
    el_path = tmp_path / "elements.json"
    import json
    el_path.write_text(json.dumps(elements_doc), encoding="utf-8")

    assert detect_framework(proj) == "html_css"
    cmap = build_component_map(el_path, proj, tmp_path / "component-map.json")
    t1 = locate_repair_target({"region_id": "reg_0001", "primary_cause": "colour_mismatch", "recommended_action": "Fix bg"}, cmap)
    assert t1["resolved"] is True
    assert t1["selector"] == '[data-pf-id="reg_0001"]'

    t2 = locate_repair_target({"region_id": "reg_unmapped", "bbox": {"x": 10, "y": 10, "width": 20, "height": 20}, "primary_cause": "missing_element", "recommended_action": "Add"}, cmap)
    assert t2["resolved"] is False
    assert "Uncertain source mapping" in t2["recommended_action"]


def test_real_source_rollback_restores_file_without_touching_unrelated(tmp_path: Path) -> None:
    ref = make_flat_ui_640x480(tmp_path / "ref.png")
    src_file = tmp_path / "index.html"
    unrelated_file = tmp_path / "notes.txt"
    src_file.write_text("<div>good-v1</div>", encoding="utf-8")
    unrelated_file.write_text("user notes", encoding="utf-8")

    tracker = tmp_path / "reconstruction.json"
    init_tracker(tracker, ref, 640, 480)

    good_img = make_flat_ui_640x480(tmp_path / "good.png", shift_button_x=0)
    cmp_good = compare_layers(ref, good_img, tmp_path / "cmp_good")
    record_iteration(tracker, good_img, cmp_good["metrics"], tracked_files=[src_file], changes_made=["Good baseline"])

    # Introduce regressed edit
    src_file.write_text("<div>broken-v2</div>", encoding="utf-8")
    bad_img = make_flat_ui_640x480(tmp_path / "bad.png", bg_color=(120, 130, 140))
    cmp_bad = compare_layers(ref, bad_img, tmp_path / "cmp_bad")
    e2 = record_iteration(tracker, bad_img, cmp_bad["metrics"], tracked_files=[src_file], changes_made=["Bad bg"])
    assert e2["status"] == "regressed"

    rb = rollback_to_best(tracker, e2["iteration"], reason="Background colour regressed")
    assert rb["restore"]["restored_from_iteration"] == 1
    assert src_file.read_text(encoding="utf-8") == "<div>good-v1</div>"
    assert unrelated_file.read_text(encoding="utf-8") == "user notes"


def test_unified_pipeline_and_anti_gaming_quality_gate(tmp_path: Path) -> None:
    ref = make_flat_ui_640x480(tmp_path / "ref.png")
    work = tmp_path / "work"
    manifest = run_analyze(ref, work, mode="demo")
    assert manifest["width"] == 640
    assert manifest["height"] == 480

    # Identical reconstruction -> PASS
    summary_pass = run_verify(ref, ref, work)
    assert summary_pass["quality_gate"]["status"] == "PASS"

    # Anti-gaming: tamper with reference hash
    cfg = load_config()
    cmp_rep = compare_layers(ref, ref, tmp_path / "cmp_ag")
    gate_tamper = evaluate_quality_gate(
        cmp_rep, None, cfg, expected_ref_hash="0" * 64, reference_path=ref
    )
    assert gate_tamper["status"] == "BLOCKED"

    rep = run_report(work)
    assert rep["iterations_count"] >= 1


def test_cli_doctor_executes() -> None:
    env = check_environment()
    assert env["required_ok"] is True
    proc = subprocess.run(
        [sys.executable, "-m", "pixelforge", "doctor"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert '"required_ok": true' in proc.stdout


def test_existing_demo_example_runs_through_v2_diagnostics(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parent.parent.parent
    demo_ref = repo_root / "demo_reconstruction" / "reference.png"
    demo_iter = repo_root / "demo_reconstruction" / "work" / "iter_04.png"
    demo_regions = repo_root / "demo_reconstruction" / "work" / "regions.json"
    if demo_ref.exists() and demo_iter.exists():
        diag = run_recursive_verification(
            demo_ref, demo_iter, tmp_path / "demo_diag", regions_json_path=demo_regions
        )
        assert diag["dimension_match"] is True
        assert diag["global_metrics"]["ssim"] > 0.95
