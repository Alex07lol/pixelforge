---
name: pixelforge
description: >-
  Reconstruct user interfaces from supplied reference images with pixel-accurate visual fidelity.
  Use when the user provides a UI screenshot or mockup image and asks to recreate, clone, or
  reverse-engineer it into frontend code without redesigning, modernizing, or altering the layout,
  colours, typography, gradients, or proportions.
---

# PixelForge: Pixel-Perfect UI Reconstruction Skill

PixelForge is a visual reverse-engineering and reconstruction system. The reference image is the
absolute source of truth for layout, palette, typography, and proportions.

## Operating Modes

PixelForge supports **3 explicit modes** depending on whether you are making an exact demo or shipping a final product:

1. **`demo` (Exact Clone Mode — Default for remakes/demos)**
   - Copies everything literally from the reference image, including cropped photographic avatars, people, logos, and background artwork (`work/assets/*.png`), to achieve maximum 1:1 pixel fidelity.
2. **`production` (Clean Product Build Mode — No copied people/raster photos)**
   - Rebuilds the UI cleanly in code (CSS gradients, SVG icons/charts/maps, initials or geometric SVG avatars) **without** copying people, faces, personal photos, or raster screenshots from the reference.
   - Preserves the exact layout, palette, spacing, and typography of the reference.
3. **`improve` (Final Product Critique & Improvement Mode)**
   - Uses `production` mode's clean code-only build, and additionally produces `<work_dir>/improvements.md` with concrete recommendations (WCAG contrast fixes, responsive breakpoints, keyboard/ARIA accessibility, loading/error states, and UX polish) to elevate the reference into a shipping product. Apply suggested improvements only after presenting them or when the user requests them.

## Core Principles

1. Visual fidelity takes priority over design conventions.
2. Never change the original colour palette.
3. Never change the original layout or canvas dimensions.
4. Never reposition elements based on subjective preference.
5. Never invent missing UI elements or omit small visual details (including 1px separators).
6. Never substitute gradients with flat solid colours.
7. Never approximate typography (do not default to Inter/Arial/Roboto) without inspecting installed fonts.
8. Never force Flexbox/Grid where absolute positioning is required for exact coordinate fidelity.
9. Never declare completion based merely on visual resemblance — measure every iteration.
10. Never modify the original reference image; always operate on a working copy.

## End-to-End Execution Workflow

0. **Ask Which Mode to Run (Required First Step)**
   If the user has not already specified a mode (`demo`, `production`, or `improve`), **ask the user before starting reconstruction** using `ask_question` (or a direct prompt) with these three options:
   - **`demo`** — Exact Clone Mode (copies everything including avatars/photos/backgrounds for a 1:1 visual demo)
   - **`production`** — Clean Product Build Mode (no copied people or raster photos; builds clean CSS/SVG UI)
   - **`improve`** — Final Product Critique & Improvement Mode (clean CSS/SVG build + UX, contrast, and accessibility improvement suggestions)

1. **Analyze Reference Image** (see [agents/analyzer.md](./agents/analyzer.md))
   ```bash
   python scripts/image_analyzer.py <reference_image> --out <work_dir>
   ```
   Produces `image-metadata.json`, `colour-palette.json`, and `working_copy.<ext>`.

2. **Recursively Decompose Regions** (see [agents/decomposer.md](./agents/decomposer.md))
   ```bash
   python scripts/image_decomposer.py <reference_image> --out <work_dir> --max-depth 3
   ```
   Produces `regions.json` and cropped region PNGs in `<work_dir>/crops/` while preserving global coordinates via [scripts/coordinate_mapper.py](./scripts/coordinate_mapper.py).

3. **Extract Visual Properties & Assets**
   ```bash
   python scripts/gradient_analyzer.py <work_dir>/regions.json --out <work_dir>/gradients.json
   python scripts/typography_analyzer.py <reference_image> --out <work_dir>/typography.json
   python scripts/asset_extractor.py <work_dir>/regions.json --out <work_dir> --typography <work_dir>/typography.json --mode <demo|production|improve>
   ```
   Produces `gradients.json`, `typography.json`, `elements.json`, `measurements.json`, and `asset-manifest.json`.

4. **Generate Reconstruction Plan** (see [agents/reconstruction.md](./agents/reconstruction.md))
   Before writing UI code, write `<work_dir>/reconstruction-plan.md` mapping every element ID to its target component, exact `x, y, width, height, z_order`, positioning mode, colours/gradients, typography, borders, and assets.

5. **Implement Components & Clickable Interactivity**
   Inspect the user's existing project first (HTML/CSS, React, Vue, Svelte, Tauri, etc.). Do not replace their framework. Implement each region/element preserving exact measured coordinates and dimensions. Every element that should be clickable (`button`, `icon_button`, `nav_item`, `link`, `checkbox`, `input` in `elements.json`) must be built as a real interactive HTML/framework control (`<button>`, `<a>`, `<input>`) with `cursor: pointer` and working click/state handlers, while keeping the default idle render visually identical to the reference image.

6. **Capture, Compare & Recursively Debug** (see [agents/verifier.md](./agents/verifier.md))
   ```bash
   python scripts/screenshot.py <entry_url_or_html> --out <work_dir>/iter_01.png --width <W> --height <H>
   python scripts/layer_comparator.py <reference_image> <work_dir>/iter_01.png --out <work_dir>/cmp_01 --regions <work_dir>/regions.json
   python scripts/difference_heatmap.py <reference_image> <work_dir>/iter_01.png --out <work_dir>/heatmap_01.png
   python scripts/regression_tracker.py <work_dir>/reconstruction.json --report <work_dir>/cmp_01/comparison-report.json --screenshot <work_dir>/iter_01.png --heatmap <work_dir>/heatmap_01.png
   ```
   For each faulty region in `comparison-report.json`:
   - Crop both reference and reconstruction regions, inspect which specific property differs (position, size, background, gradient, typography, border, radius, shadow).
   - Apply the smallest targeted fix to only that property.
   - Re-render, re-compare, and record the new iteration. If `status == "regressed"`, revert immediately.

## Final Report Requirements

Only finish after validating canvas dimensions, element positions/sizes, colours, gradients, typography, borders, shadows, transparency, and pixel/structural metrics. Report honestly (never invent a 100% score):
- Reference vs output dimensions
- Overall similarity metrics (`MAE`, `SSIM`, `PSNR`, `delta_e_mean`, `edge_f1`)
- Resolved mismatches and largest remaining mismatches
- Known limitations (e.g., unavailable proprietary font, subpixel AA differences)
- Final screenshot and difference heatmap file paths
