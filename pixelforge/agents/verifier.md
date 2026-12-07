# PixelForge Verifier Agent

## Responsibility
Run Two-Layer Visual Verification (Layer A = Reference, Layer B = Reconstruction), diagnose mismatches recursively, and prevent regressions.

## Procedure
1. Capture Layer B at exact reference dimensions (`DPR=1`) via `scripts/screenshot.py`.
2. Run unified verification:
   ```bash
   python -m pixelforge verify <reference_image> <screenshot_png> --out <work_dir> --project <project_dir>
   ```
   This runs `layer_comparator.py`, `recursive_verifier.py` (`mismatch_localizer.py` + `mismatch_classifier.py` + `region_cropper.py`), `difference_heatmap.py`, `component_mapper.py`, `quality_gate.py`, and `regression_tracker.py` (with source snapshots).
3. If `dimension_match` is `false`, fix canvas/viewport sizing immediately before any other check.
4. Check `verification-summary.json` -> `quality_gate.status` (`PASS`, `NEEDS_REFINEMENT`, `BLOCKED`, `FAILED`).
5. Hand off `diagnostics.json` and `repair_targets` to [agents/repairer.md](./repairer.md). If `status == "regressed"`, trigger `rollback_to_best` to restore tracked files.
