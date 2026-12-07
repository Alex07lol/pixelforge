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

1. **Analyze, Decompose & Extract Properties** (see [agents/analyzer.md](./agents/analyzer.md), [agents/decomposer.md](./agents/decomposer.md))
   Run the unified V2 pipeline (or individual scripts in `scripts/`):
   ```bash
   python -m pixelforge analyze <reference_image> --out <work_dir> --mode <demo|production|improve>
   ```
   Produces `image-metadata.json`, `colour-palette.json`, `regions.json`, `gradients.json`, `typography.json`, `elements.json`, `measurements.json`, `asset-manifest.json`, and `pipeline-manifest.json`.

2. **Generate Reconstruction Plan** (see [agents/reconstruction.md](./agents/reconstruction.md))
   Before writing UI code, write `<work_dir>/reconstruction-plan.md` mapping every element ID to its target component, exact `x, y, width, height, z_order`, positioning mode, colours/gradients, typography, borders, shadows, and assets.

3. **Detect Target Platform & Implement Natively**
   Inspect the user's existing project first using `python -m pixelforge detect <project_dir>` (supports Web HTML/CSS/React/Vue/Svelte, Rust Tauri/egui/iced/Slint, Java Swing/JavaFX/Minecraft 1.8.9 Forge & modern Fabric/Forge, and C/C++ Qt/ImGui/SDL). Never force a native desktop, Rust, Java, or Minecraft project into HTML/CSS. Consume `<work_dir>/ui-ir.json` via the matching adapter in `adapters/`, tag elements with `data-pf-id="<element_id>"` (or `// pf_id=<element_id>` in native code), and wire interactive controls while keeping the default idle render visually identical to the reference.

4. **Capture, Recursively Diagnose & Repair** (see [agents/verifier.md](./agents/verifier.md), [agents/repairer.md](./agents/repairer.md))
   ```bash
   python scripts/screenshot.py <entry_url_or_html> --out <work_dir>/iter_01.png --width <W> --height <H>
   python -m pixelforge verify <reference_image> <work_dir>/iter_01.png --out <work_dir> --project <project_dir>
   ```
   Inspect `<work_dir>/verification-summary.json` and `<work_dir>/diagnostics.json`:
   - Apply the smallest targeted fix to the mapped `source_file` and `selector` for each diagnosed mismatch.
   - Re-render and re-run `python -m pixelforge verify ...` until `quality_gate.status == "PASS"` or iteration limits are reached.
   - If an iteration regresses, invoke `rollback_to_best` to restore tracked source files cleanly.

## Final Report Requirements

Only finish after validating canvas dimensions, element positions/sizes, colours, gradients, typography, borders, shadows, transparency, and pixel/structural metrics. Report honestly (never invent a 100% score):
- Reference vs output dimensions
- Overall similarity metrics (`MAE`, `SSIM`, `PSNR`, `delta_e_mean`, `edge_f1`)
- Resolved mismatches and largest remaining mismatches
- Known limitations (e.g., unavailable proprietary font, subpixel AA differences)
- Final screenshot and difference heatmap file paths
