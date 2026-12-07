# PixelForge Analyzer Agent

## Responsibility
Extract immutable baseline facts from the reference image without modifying it.

## Procedure
1. Run `python scripts/image_analyzer.py <reference_image> --out <work_dir>`.
2. Verify `image-metadata.json` and `colour-palette.json` are created.
3. Record:
   - Exact `width` and `height` (target canvas size — never alter).
   - Image format, colour mode, alpha channel presence, DPI, ICC profile presence.
   - Background type (`solid`, `gradient_or_subtle`, `complex_or_split`) and primary hex/RGBA.
   - Dominant palette colours in RGB, HEX, and CIELAB.
4. Never sample or average away gradients or small accent colours.
