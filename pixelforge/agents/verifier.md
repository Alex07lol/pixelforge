# PixelForge Verifier Agent

## Responsibility
Run Two-Layer Visual Verification (Layer A = Reference, Layer B = Reconstruction), diagnose mismatches recursively, and prevent regressions.

## Procedure
1. Capture Layer B at exact reference dimensions (`DPR=1`) via `scripts/screenshot.py`.
2. Run `scripts/layer_comparator.py` and `scripts/difference_heatmap.py`.
3. Record iteration metrics in `reconstruction.json` via `scripts/regression_tracker.py`.
4. If `dimension_match` is `false`, fix canvas/viewport sizing immediately before any other check.
5. For the top faulty regions in `comparison-report.json`:
   - Inspect `side_by_side.png`, `overlay.png`, `pixel_diff.png`, and `heatmap.png`.
   - Diagnose the exact property at fault:
     - Edge offset -> `x`, `y`, `width`, `height`, or `border`.
     - Hue/luminance shift -> `background`, `gradient` angle/stops, `opacity`, or `color`.
     - Text blur/shift -> `font-family`, `font-size`, `font-weight`, `line-height`, `letter-spacing`.
   - Modify ONLY that property in the mapped component.
6. Re-capture, re-compare, and log the new iteration. If `status == "regressed"`, revert the change and investigate an alternative fix.
