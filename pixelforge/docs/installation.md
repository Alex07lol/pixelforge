# PixelForge Installation

## Prerequisites

- Python 3.10+
- Required Python packages:
  ```bash
  pip install numpy opencv-python pillow rapidocr-onnxruntime pytest
  ```
- Optional (for browser screenshot capture):
  ```bash
  pip install playwright
  playwright install chromium
  ```

## Installing as an Antigravity Skill

Copy or symlink the `pixelforge/` directory into your workspace `.agents/skills/pixelforge` or global `~/.gemini/config/skills/pixelforge` directory so Antigravity discovers `SKILL.md` automatically.
