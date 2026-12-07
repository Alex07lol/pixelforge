# PixelForge — Agentic Pixel-Perfect UI Reconstruction Skill

PixelForge is a reusable agentic UI reverse-engineering and visual verification skill. It treats a reference image as the absolute specification: analyzing metadata and palettes, recursively decomposing regions with global coordinate preservation, extracting gradients/typography/assets, wiring interactive controls, and verifying reconstructions against the original via Two-Layer Visual Comparison (MAE, SSIM, PSNR, CIELAB $\Delta E$, Canny edge F1, difference heatmaps, and regression tracking).

## Repository Structure

- [`pixelforge/`](./pixelforge/) — Main skill (`SKILL.md`), modular agent instructions (`agents/`), Python CV/verification scripts (`scripts/`), JSON schemas (`schemas/`), documentation (`docs/`), and test suite (`tests/`).
- [`demo_reconstruction/`](./demo_reconstruction/) — Example reconstruction of the AdminLTE Login v2 UI (`800×600`) with measured verification iterations.
- [`launcher_reconstruction/`](./launcher_reconstruction/) — Example interactive reconstruction of a dark-mode game launcher UI (`1371×867`) with clickable controls and idle-state visual verification.

## Quick Start

```bash
pip install numpy opencv-python pillow rapidocr-onnxruntime playwright pytest
playwright install chromium
pytest pixelforge/tests -v
```
