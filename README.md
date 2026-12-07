# PixelForge — Agentic Pixel-Perfect UI Reconstruction Skill

PixelForge is a reusable agentic UI reverse-engineering and visual verification skill. It treats a reference image as the absolute specification: analyzing metadata and palettes, recursively decomposing regions with global coordinate preservation, extracting gradients/typography/assets, wiring interactive controls, and verifying reconstructions against the original via Two-Layer Visual Comparison (MAE, SSIM, PSNR, CIELAB $\Delta E$, Canny edge F1, difference heatmaps, and regression tracking).

---

## Examples (Reference vs. Reconstruction)

### 1. Game Launcher UI (`1371×867`) — Interactive Reconstruction

Every clickable control (navigation tabs, `CONNECTING` action button, version selector, account switcher, friends toggle, settings, release notes modal) is wired as a real interactive `<button>` while preserving the idle visual state.

**Side-by-Side Comparison (Left: Reference | Right: Reconstruction)**

![Launcher Side-by-Side Comparison](./launcher_reconstruction/work/cmp_03/side_by_side.png)

**Difference Heatmap**

![Launcher Difference Heatmap](./launcher_reconstruction/work/heatmap_02.png)

| Metric | Value | Source |
| :--- | :--- | :--- |
| **Dimensions** | `1371 × 867` (exact match) | [launcher_reconstruction/index.html](./launcher_reconstruction/index.html) |
| **MAE** | `6.384` | [comparison-report.json](./launcher_reconstruction/work/cmp_03/comparison-report.json) |
| **SSIM** | `0.857833` | [reconstruction.json](./launcher_reconstruction/work/reconstruction.json) |
| **PSNR** | `20.84 dB` | — |
| **CIELAB ΔE (mean)** | `3.3036` | — |

---

### 2. AdminLTE Login v2 (`800×600`) — Web Reference Reconstruction

Reconstructed from [AdminLTE Login v2](https://adminlte.io/themes/v3/pages/examples/login-v2.html) with exact `800×600` coordinates, extracted input icons, and measured regression tracking across 4 iterations.

**Side-by-Side Comparison (Left: Reference | Right: Reconstruction)**

![AdminLTE Side-by-Side Comparison](./demo_reconstruction/work/cmp_04/side_by_side.png)

**Difference Heatmap**

![AdminLTE Difference Heatmap](./demo_reconstruction/work/heatmap_04.png)

| Metric | Value | Source |
| :--- | :--- | :--- |
| **Dimensions** | `800 × 600` (exact match) | [demo_reconstruction/index.html](./demo_reconstruction/index.html) |
| **MAE** | `2.3185` (best) / `2.3497` (iter 4) | [comparison-report.json](./demo_reconstruction/work/cmp_04/comparison-report.json) |
| **SSIM** | `0.959065` (best) / `0.958861` (iter 4) | [reconstruction.json](./demo_reconstruction/work/reconstruction.json) |
| **PSNR** | `22.183 dB` | — |
| **CIELAB ΔE (mean)** | `1.3676` | — |

---

### 3. Purple Neon Dashboard (`860×645`) — Interactive Reconstruction

Interactive dark-purple dashboard with glowing SVG balance gauge (`Change goal` modal), live transaction search filter, clickable city selector (`Location`), sales range switcher, and clickable transaction rows.

**Side-by-Side Comparison (Left: Reference | Right: Reconstruction)**

![Dashboard Side-by-Side Comparison](./dashboard_reconstruction/work/cmp_02/side_by_side.png)

**Difference Heatmap**

![Dashboard Difference Heatmap](./dashboard_reconstruction/work/heatmap_02.png)

| Metric | Value | Source |
| :--- | :--- | :--- |
| **Dimensions** | `860 × 645` (exact match) | [dashboard_reconstruction/index.html](./dashboard_reconstruction/index.html) |
| **MAE** | `8.2754` | [comparison-report.json](./dashboard_reconstruction/work/cmp_02/comparison-report.json) |
| **SSIM** | `0.871526` | [reconstruction.json](./dashboard_reconstruction/work/reconstruction.json) |
| **PSNR** | `21.378 dB` | — |
| **CIELAB ΔE (mean)** | `4.5591` | — |

---

## Repository Structure

- [`pixelforge/`](./pixelforge/) — Main skill (`SKILL.md`), modular agent instructions (`agents/`), Python CV/verification scripts (`scripts/`), JSON schemas (`schemas/`), documentation (`docs/`), example config (`examples/`), and test suite (`tests/`).
- [`launcher_reconstruction/`](./launcher_reconstruction/) — Interactive `1371×867` game launcher UI reconstruction and verification artifacts.
- [`demo_reconstruction/`](./demo_reconstruction/) — `800×600` AdminLTE Login v2 UI reconstruction and verification artifacts.
- [`dashboard_reconstruction/`](./dashboard_reconstruction/) — Interactive `860×645` purple neon dashboard UI reconstruction and verification artifacts.

## Quick Start & Multi-Harness Installation

```bash
pip install setuptools numpy opencv-python pillow rapidocr-onnxruntime playwright pytest
pip install -e ./pixelforge --no-build-isolation --no-deps
playwright install chromium

# Verify environment & inspect certified adapters
python -m pixelforge doctor
python -m pixelforge capabilities

# Install PixelForge as a skill on Antigravity, Claude Code, Codex, Cursor, Windsurf, Cline, FreeBuff, DeepSeek, etc.
python -m pixelforge install-skill --harness all --target .

# Run full test suite (including Java Swing, Rust rustc, and C++ g++ native integration tests)
pytest pixelforge/tests -v
```

See [pixelforge/docs/platforms.md](./pixelforge/docs/platforms.md) for the full 11-stage adapter certification matrix.
