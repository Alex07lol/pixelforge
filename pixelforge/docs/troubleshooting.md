# PixelForge V2 Troubleshooting

## Playwright Screenshot Capture Hangs on Windows Sandbox
Chromium browser launches on Windows may require running outside restricted OS sandboxes. Run `screenshot.py` with network/browser access enabled (`BypassSandbox: true` in sandboxed agent harnesses).

## Missing Optional Dependencies
Run `python -m pixelforge doctor` to inspect Python version and dependencies:
- **RapidOCR unavailable**: Typography OCR returns an empty list with `ocr_engine: "unavailable"` instead of crashing. Install with `pip install rapidocr-onnxruntime`.
- **Playwright unavailable**: Install with `pip install playwright && playwright install chromium`.

## Dimension Mismatch Errors
PixelForge never silently resizes Layer A or Layer B. Ensure your HTML/CSS root container matches the exact `width x height` in `image-metadata.json` and capture with `device_scale_factor=1`.
