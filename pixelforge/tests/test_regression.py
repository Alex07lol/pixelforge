"""Tests for Iteration and Regression Manager and targeted repair improvement."""

from pathlib import Path

from fixtures.generate_fixtures import make_flat_ui_640x480
from layer_comparator import compare_layers
from regression_tracker import init_tracker, mark_reverted, record_iteration


def test_targeted_repair_improves_and_regression_is_flagged(tmp_path: Path) -> None:
    ref = make_flat_ui_640x480(tmp_path / "ref.png")
    tracker = tmp_path / "reconstruction.json"
    init_tracker(tracker, ref, 640, 480, framework="html_css", output_dir=str(tmp_path))

    # Iteration 1 (baseline): shifted button + missing badge
    iter1_img = make_flat_ui_640x480(tmp_path / "iter1.png", shift_button_x=3, remove_badge=True)
    cmp1 = compare_layers(ref, iter1_img, tmp_path / "cmp1")
    e1 = record_iteration(tracker, iter1_img, cmp1["metrics"], changes_made=["Baseline"])
    assert e1["status"] == "baseline"

    # Iteration 2 (targeted repair): fix missing badge while keeping button shift
    iter2_img = make_flat_ui_640x480(tmp_path / "iter2.png", shift_button_x=3, remove_badge=False)
    cmp2 = compare_layers(ref, iter2_img, tmp_path / "cmp2")
    e2 = record_iteration(tracker, iter2_img, cmp2["metrics"], changes_made=["Restored missing badge"])
    assert e2["status"] == "improved"
    assert cmp2["metrics"]["mae"] < cmp1["metrics"]["mae"]

    # Iteration 3 (regression): accidentally change background colour
    iter3_img = make_flat_ui_640x480(tmp_path / "iter3.png", shift_button_x=3, bg_color=(180, 190, 210))
    cmp3 = compare_layers(ref, iter3_img, tmp_path / "cmp3")
    e3 = record_iteration(tracker, iter3_img, cmp3["metrics"], changes_made=["Bad background edit"])
    assert e3["status"] == "regressed"

    reverted = mark_reverted(tracker, e3["iteration"])
    assert reverted["status"] == "reverted"
