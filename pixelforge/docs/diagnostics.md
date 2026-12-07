# PixelForge V2 Diagnostics Guide

## Recursive Mismatch Localization

When `python -m pixelforge verify <ref> <rec> --out <work_dir> --project <proj>` runs, PixelForge executes:

1. **Global Layer Comparison** (`scripts/layer_comparator.py`): Computes MAE, SSIM, PSNR, CIELAB $\Delta E$, Canny edge F1, and generates `side_by_side.png`, `overlay.png`, `pixel_diff.png`, and `edge_diff.png`.
2. **Spatial Mismatch Clustering** (`scripts/mismatch_localizer.py`): Thresholds CIELAB $\Delta E$ (`> 3.5`), clusters neighbouring pixels, extracts bounding boxes, and maps them to `regions.json` (while preserving unassigned clusters).
3. **Recursive Investigation & Classification** (`scripts/recursive_verifier.py`, `scripts/mismatch_classifier.py`, `scripts/region_cropper.py`): Recursively drills down only into mismatched regions, generates local crops (`ref.png`, `rec.png`, `side_by_side.png`, `overlay.png`, `heatmap.png`), and classifies root causes (`missing_element`, `extra_element`, `element_displacement`, `gradient_mismatch`, `colour_mismatch`, `typography_mismatch`, `border_or_separator_error`).
4. **Component-to-Source Mapping** (`scripts/component_mapper.py`): Links diagnosed `region_id` entries to exact `source_file` and `selector` targets in `verification-summary.json`.
