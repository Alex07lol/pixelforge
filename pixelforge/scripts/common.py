"""Shared image, color, and JSON utilities for PixelForge scripts."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image


def ensure_dir(path: str | Path) -> Path:
    """Create directory if missing and return its Path."""
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def load_json(path: str | Path) -> Any:
    """Load JSON from disk using UTF-8."""
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def save_json(data: Any, path: str | Path) -> Path:
    """Write JSON to disk cleanly with indentation."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
    return p


def create_working_copy(source_path: str | Path, work_dir: str | Path) -> Path:
    """Copy the reference image to a working directory so the original is never modified."""
    src = Path(source_path).resolve()
    if not src.exists():
        raise FileNotFoundError(f"Reference image not found: {src}")
    out_dir = ensure_dir(work_dir)
    dst = out_dir / f"working_copy{src.suffix.lower() or '.png'}"
    if src != dst:
        shutil.copy2(src, dst)
    return dst


def load_rgba(image_path: str | Path) -> np.ndarray:
    """Load an image as an (H, W, 4) uint8 RGBA numpy array."""
    with Image.open(image_path) as img:
        rgba = img.convert("RGBA")
        return np.array(rgba, dtype=np.uint8)


def load_rgb(image_path: str | Path) -> np.ndarray:
    """Load an image as an (H, W, 3) uint8 RGB numpy array."""
    with Image.open(image_path) as img:
        rgb = img.convert("RGB")
        return np.array(rgb, dtype=np.uint8)


def rgba_to_hex(rgba: tuple[int, int, int, int] | list[int]) -> str:
    """Convert RGBA tuple to #RRGGBB or #RRGGBBAA when alpha < 255."""
    r, g, b = int(rgba[0]), int(rgba[1]), int(rgba[2])
    a = int(rgba[3]) if len(rgba) > 3 else 255
    if a < 255:
        return f"#{r:02X}{g:02X}{b:02X}{a:02X}"
    return f"#{r:02X}{g:02X}{b:02X}"


def rgb_to_hex(rgb: tuple[int, int, int] | list[int]) -> str:
    """Convert RGB tuple to #RRGGBB."""
    return f"#{int(rgb[0]):02X}{int(rgb[1]):02X}{int(rgb[2]):02X}"


def rgb_to_lab(rgb_array: np.ndarray) -> np.ndarray:
    """Convert an (..., 3) uint8 RGB array into float32 CIELAB (L* in [0,100], a*, b* in [-128,127])."""
    arr = np.asarray(rgb_array, dtype=np.uint8)
    orig_shape = arr.shape
    flat = arr.reshape(-1, 1, 3)
    bgr = cv2.cvtColor(flat, cv2.COLOR_RGB2BGR)
    lab = cv2.cvtColor(bgr.astype(np.float32) / 255.0, cv2.COLOR_BGR2Lab)
    return lab.reshape(orig_shape).astype(np.float32)


def delta_e_cie76(rgb_a: np.ndarray, rgb_b: np.ndarray) -> np.ndarray:
    """Compute per-pixel CIE76 Delta-E between two RGB arrays."""
    lab_a = rgb_to_lab(rgb_a)
    lab_b = rgb_to_lab(rgb_b)
    diff = lab_a - lab_b
    return np.sqrt(np.sum(diff * diff, axis=-1))


def clamp_bbox(x: int, y: int, w: int, h: int, img_w: int, img_h: int) -> dict[str, int]:
    """Clamp a bounding box to canvas bounds, ensuring width and height >= 1."""
    cx = max(0, min(int(x), img_w - 1))
    cy = max(0, min(int(y), img_h - 1))
    cw = max(1, min(int(w), img_w - cx))
    ch = max(1, min(int(h), img_h - cy))
    return {"x": cx, "y": cy, "width": cw, "height": ch}
