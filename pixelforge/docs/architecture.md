# PixelForge Architecture

PixelForge treats UI reconstruction as a measurable visual reverse-engineering pipeline rather than a single-shot generative task.

## Subsystems

1. **Reference Image Analyzer & Metadata Extractor** ([image_analyzer.py](../scripts/image_analyzer.py)): Creates an immutable working copy, extracts dimensions, format, colour mode, alpha statistics, DPI, ICC profile, background profile, and dominant CIELAB/RGB/HEX palette.
2. **Recursive Image Decomposer & Coordinate Mapper** ([image_decomposer.py](../scripts/image_decomposer.py), [coordinate_mapper.py](../scripts/coordinate_mapper.py)): Segments the canvas into a hierarchical region tree, upsamples small crops for detail inspection, and maps all local coordinates back to global image coordinates.
3. **Gradient Recognition Engine** ([gradient_analyzer.py](../scripts/gradient_analyzer.py)): Fits solid fills, linear gradients (angle + multi-stop), and radial gradients, then verifies them by rendering and measuring CIELAB Delta-E.
4. **Typography Recognition Engine** ([typography_analyzer.py](../scripts/typography_analyzer.py)): Locates text via RapidOCR, estimates font size, line height, and colours, and scores locally installed system fonts by rendering and comparing glyphs.
5. **Asset Extraction Engine** ([asset_extractor.py](../scripts/asset_extractor.py)): Extracts icons/badges/images as PNG assets, detects borders and corner radii, and compiles `elements.json`, `measurements.json`, and `asset-manifest.json`.
6. **Screenshot Capture Engine** ([screenshot.py](../scripts/screenshot.py)): Captures exact `width x height` screenshots at `device_scale_factor=1` via Playwright.
7. **Two-Layer Comparison & Heatmap Engine** ([layer_comparator.py](../scripts/layer_comparator.py), [difference_heatmap.py](../scripts/difference_heatmap.py)): Compares Layer A (Reference) and Layer B (Reconstruction) using MAE, SSIM, PSNR, CIELAB Delta-E, Canny edge F1, opacity overlays, and per-region mismatch ranking.
8. **Iteration & Regression Manager** ([regression_tracker.py](../scripts/regression_tracker.py)): Tracks every iteration in `reconstruction.json`, detects regressions against the previous best result, and records reverts.
