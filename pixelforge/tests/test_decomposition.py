"""Tests for image analysis, recursive decomposition, coordinate mapping, gradients, typography, and assets."""

from pathlib import Path

from asset_extractor import extract_assets_and_elements
from coordinate_mapper import BoundingBox, global_to_local, local_to_global
from fixtures.generate_fixtures import (
    make_flat_ui_640x480,
    make_gradient_ui,
    make_overlapping_transparency_shadow_ui,
    make_typography_ui,
)
from gradient_analyzer import analyze_gradient
from image_analyzer import analyze_image
from image_decomposer import decompose_image
from common import load_rgb
from typography_analyzer import analyze_typography


def test_coordinate_roundtrip() -> None:
    parent = BoundingBox(100, 50, 200, 150)
    local = BoundingBox(20, 30, 40, 16)
    glob = local_to_global(local, parent, scale=2.0)
    assert glob == BoundingBox(110, 65, 20, 8)
    back = global_to_local(glob, parent, scale=2.0)
    assert back == local


def test_analyze_and_decompose_640x480_with_1px_separators(tmp_path: Path) -> None:
    ref = make_flat_ui_640x480(tmp_path / "ref.png")
    work = tmp_path / "work"

    meta_res = analyze_image(ref, work)
    meta = meta_res["metadata"]
    assert meta["width"] == 640
    assert meta["height"] == 480
    assert Path(meta["working_copy_path"]).exists()

    regions_res = decompose_image(ref, work, max_depth=3)
    regions = regions_res["flat_regions"]
    assert len(regions) >= 4
    kinds = {r["kind"] for r in regions}
    assert "separator" in kinds

    synth = extract_assets_and_elements(work / "regions.json", work)
    assert len(synth["elements"]["elements"]) == len(regions)

    prod_synth = extract_assets_and_elements(work / "regions.json", tmp_path / "prod_work", mode="production")
    assert prod_synth["manifest"]["mode"] == "production"
    assert all(a["path"] is None and a["replacement_strategy"] == "svg_or_initials_placeholder" for a in prod_synth["manifest"]["assets"])


def test_gradient_recognition(tmp_path: Path) -> None:
    grad_img = make_gradient_ui(tmp_path / "grad.png")
    rgb = load_rgb(grad_img)
    header_crop = rgb[20:100, 20:380]
    res = analyze_gradient(header_crop)
    assert res["type"] == "linear_gradient"
    assert res["fit_mae"] < 5.0
    assert len(res["stops"]) >= 2


def test_typography_extraction(tmp_path: Path) -> None:
    typo_img = make_typography_ui(tmp_path / "typo.png", font_size=26)
    res = analyze_typography(typo_img, tmp_path / "typography.json", max_font_candidates=6)
    texts = " ".join(t["text"] for t in res["text_elements"])
    assert "PixelForge" in texts or "Dashboard" in texts


def test_transparency_and_overlapping_elements(tmp_path: Path) -> None:
    img_path = make_overlapping_transparency_shadow_ui(tmp_path / "overlap.png")
    meta = analyze_image(img_path, tmp_path / "work")["metadata"]
    assert meta["alpha"]["has_alpha_channel"] is True
    decomp = decompose_image(img_path, tmp_path / "work", max_depth=2)
    assert len(decomp["flat_regions"]) >= 2
