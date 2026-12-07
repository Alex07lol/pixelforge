"""Tests for Two-Layer Comparison Engine, Difference Heatmap, and controlled error detection."""

from pathlib import Path

from difference_heatmap import generate_heatmap
from fixtures.generate_fixtures import (
    make_flat_ui_640x480,
    make_gradient_ui,
    make_typography_ui,
)
from image_decomposer import decompose_image
from layer_comparator import compare_layers


def test_identical_images_pass_high_fidelity(tmp_path: Path) -> None:
    ref = make_flat_ui_640x480(tmp_path / "ref.png")
    res = compare_layers(ref, ref, tmp_path / "cmp")
    assert res["dimension_match"] is True
    assert res["metrics"]["mae"] == 0.0
    assert res["metrics"]["ssim"] == 1.0
    assert res["metrics"]["delta_e_mean"] == 0.0


def test_dimension_mismatch_is_explicitly_rejected(tmp_path: Path) -> None:
    ref = make_flat_ui_640x480(tmp_path / "ref.png")
    wrong = make_gradient_ui(tmp_path / "wrong.png")
    res = compare_layers(ref, wrong, tmp_path / "cmp")
    assert res["dimension_match"] is False
    assert "Dimension mismatch" in res["error"]


def test_controlled_errors_detected_and_localized(tmp_path: Path) -> None:
    ref = make_flat_ui_640x480(tmp_path / "ref.png")
    work = tmp_path / "work"
    decompose_image(ref, work, max_depth=2)
    regions_json = work / "regions.json"

    # 1. Shift button by 3px
    shifted = make_flat_ui_640x480(tmp_path / "shifted.png", shift_button_x=3)
    cmp_shift = compare_layers(ref, shifted, tmp_path / "cmp_shift", regions_json)
    assert cmp_shift["metrics"]["mae"] > 0.0
    assert len(cmp_shift["faulty_regions"]) >= 1

    # 2. Change background colour
    recolored = make_flat_ui_640x480(tmp_path / "recolored.png", bg_color=(210, 220, 235))
    cmp_bg = compare_layers(ref, recolored, tmp_path / "cmp_bg", regions_json)
    assert cmp_bg["metrics"]["delta_e_mean"] > 2.0

    # 3. Remove small badge element
    missing = make_flat_ui_640x480(tmp_path / "missing.png", remove_badge=True)
    cmp_missing = compare_layers(ref, missing, tmp_path / "cmp_missing", regions_json)
    assert cmp_missing["metrics"]["mae"] > 0.0
    assert len(cmp_missing["faulty_regions"]) >= 1

    # 4. Alter border radius
    rad = make_flat_ui_640x480(tmp_path / "rad.png", border_radius=24)
    cmp_rad = compare_layers(ref, rad, tmp_path / "cmp_rad", regions_json)
    assert cmp_rad["metrics"]["mae"] > 0.0

    # 5. Heatmap generation
    hm = generate_heatmap(ref, shifted, tmp_path / "heatmap.png", regions_to_highlight=cmp_shift["faulty_regions"])
    assert hm.exists()


def test_gradient_and_font_size_errors_detected(tmp_path: Path) -> None:
    ref_grad = make_gradient_ui(tmp_path / "ref_grad.png", flatten_gradient=False)
    flat_grad = make_gradient_ui(tmp_path / "flat_grad.png", flatten_gradient=True)
    cmp_g = compare_layers(ref_grad, flat_grad, tmp_path / "cmp_g")
    assert cmp_g["metrics"]["mae"] > 3.0
    assert cmp_g["metrics"]["ssim"] < 0.99

    ref_typo = make_typography_ui(tmp_path / "ref_typo.png", font_size=24)
    bad_typo = make_typography_ui(tmp_path / "bad_typo.png", font_size=30)
    cmp_t = compare_layers(ref_typo, bad_typo, tmp_path / "cmp_t")
    assert cmp_t["metrics"]["mae"] > 0.5
    assert cmp_t["metrics"]["edge_f1"] < 0.98
