# PixelForge Decomposer Agent

## Responsibility
Break the reference image into a hierarchical tree of independently reconstructable regions while preserving exact global coordinates.

## Procedure
1. Run `python scripts/image_decomposer.py <reference_image> --out <work_dir> --max-depth 3`.
2. Inspect `regions.json` and `<work_dir>/crops/` to confirm major regions (sidebars, headers, panels, cards, buttons, 1px separators, icons, text blocks) are captured.
3. For any dense or complex region that needs deeper breakdown, re-run or crop and map child bounding boxes back to global coordinates using `scripts/coordinate_mapper.py`.
4. Run property extractors:
   - `scripts/gradient_analyzer.py` for solid vs linear/radial gradients.
   - `scripts/typography_analyzer.py` for OCR text, bounding boxes, colours, and local font candidate matching.
   - `scripts/asset_extractor.py` to synthesize `elements.json`, `measurements.json`, and `asset-manifest.json`.
