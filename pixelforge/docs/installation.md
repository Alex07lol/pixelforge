# PixelForge Installation

## Prerequisites

- Python 3.10+ (tested with Python 3.10+ compatible syntax)
- Required Python packages:
  ```bash
  pip install -e ./pixelforge
  # or directly:
  pip install numpy opencv-python pillow
  ```
- Optional packages:
  ```bash
  # OCR text extraction:
  pip install rapidocr-onnxruntime
  # Browser screenshot capture:
  pip install playwright && playwright install chromium
  # Development tests:
  pip install pytest
  ```
- Verify your environment:
  ```bash
  python -m pixelforge doctor
  ```

## Installing as an Antigravity Skill

Copy or symlink the `pixelforge/` directory into your workspace `.agents/skills/pixelforge` or global `~/.gemini/config/skills/pixelforge` directory so Antigravity discovers `SKILL.md` automatically.
