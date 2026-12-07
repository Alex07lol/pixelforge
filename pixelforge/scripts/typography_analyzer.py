"""Typography Recognition & Font Candidate Matching Engine for PixelForge."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from common import load_rgba, rgb_to_hex, save_json

try:
    from rapidocr_onnxruntime import RapidOCR
    _HAS_RAPIDOCR = True
except ImportError:  # pragma: no cover
    _HAS_RAPIDOCR = False


def discover_system_fonts(limit: int = 80, extra_dirs: list[str | Path] | None = None) -> list[dict[str, str]]:
    """Discover locally installed and project-local TrueType/OpenType font files."""
    font_dirs: list[Path] = [Path(d) for d in (extra_dirs or [])]
    if os.name == "nt":
        win_dir = Path(os.environ.get("WINDIR", r"C:\Windows"))
        font_dirs.append(win_dir / "Fonts")
        local_app = os.environ.get("LOCALAPPDATA")
        if local_app:
            font_dirs.append(Path(local_app) / "Microsoft" / "Windows" / "Fonts")
    else:
        font_dirs.extend([
            Path("/usr/share/fonts"),
            Path("/usr/local/share/fonts"),
            Path.home() / ".fonts",
            Path.home() / ".local" / "share" / "fonts",
            Path("/System/Library/Fonts"),
            Path("/Library/Fonts"),
            Path.home() / "Library" / "Fonts",
        ])

    fonts: list[dict[str, str]] = []
    seen: set[str] = set()
    for d in font_dirs:
        if not d.exists():
            continue
        for ext in ("*.ttf", "*.otf"):
            for fp in d.rglob(ext):
                name = fp.stem
                if name.lower() in seen:
                    continue
                seen.add(name.lower())
                fonts.append({"name": name, "path": str(fp)})
                if len(fonts) >= limit:
                    return fonts
    return fonts


def _estimate_text_color(patch_rgb: np.ndarray) -> tuple[list[int], list[int]]:
    """Estimate background and foreground (text) RGB colours in a tight text crop."""
    h, w, _ = patch_rgb.shape
    border = np.concatenate([
        patch_rgb[0, :],
        patch_rgb[h - 1, :],
        patch_rgb[:, 0],
        patch_rgb[:, w - 1],
    ], axis=0)
    bg = np.median(border, axis=0)
    dist = np.linalg.norm(patch_rgb.astype(np.float32) - bg[None, None, :], axis=2)
    fg_mask = dist > max(18.0, float(np.percentile(dist, 80)))
    if np.any(fg_mask):
        fg = np.median(patch_rgb[fg_mask], axis=0)
    else:
        fg = 255 - bg
    return [int(round(x)) for x in bg], [int(round(x)) for x in fg]


def _score_font_candidate(
    crop_gray: np.ndarray,
    text: str,
    font_path: str,
    font_size: int,
) -> float:
    """Render candidate font and compute normalized similarity score [0, 1] against crop_gray."""
    h, w = crop_gray.shape
    try:
        font = ImageFont.truetype(font_path, max(6, font_size))
    except Exception:
        return 0.0

    canvas = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(canvas)
    draw.text((0, 0), text, fill=255, font=font)
    rendered = np.array(canvas, dtype=np.float32)

    # Normalize contrast of crop_gray so foreground is bright
    c_min, c_max = float(crop_gray.min()), float(crop_gray.max())
    if c_max - c_min < 5.0:
        return 0.0
    norm_crop = ((crop_gray.astype(np.float32) - c_min) / (c_max - c_min)) * 255.0

    # Try both polarities (dark-on-light and light-on-dark)
    mae_pos = float(np.mean(np.abs(norm_crop - rendered))) / 255.0
    mae_neg = float(np.mean(np.abs((255.0 - norm_crop) - rendered))) / 255.0
    return round(1.0 - min(mae_pos, mae_neg), 4)


def analyze_typography(
    image_path: str | Path,
    output_path: str | Path | None = None,
    max_font_candidates: int = 16,
    project_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Run OCR on the reference image and match text blocks against installed + project fonts."""
    rgba = load_rgba(image_path)
    rgb = rgba[:, :, :3]
    img_h, img_w, _ = rgb.shape

    extra_dirs = [project_dir] if project_dir else None
    detections: list[dict[str, Any]] = []
    if _HAS_RAPIDOCR:
        ocr = RapidOCR()
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        result, _ = ocr(bgr)
        if result:
            fonts = discover_system_fonts(limit=max_font_candidates, extra_dirs=extra_dirs)
            for idx, item in enumerate(result):
                poly, text, ocr_conf = item[0], str(item[1]), float(item[2])
                xs = [int(round(p[0])) for p in poly]
                ys = [int(round(p[1])) for p in poly]
                x1, y1 = max(0, min(xs)), max(0, min(ys))
                x2, y2 = min(img_w, max(xs)), min(img_h, max(ys))
                bw, bh = max(1, x2 - x1), max(1, y2 - y1)

                patch_rgb = rgb[y1:y2, x1:x2]
                bg_rgb, fg_rgb = _estimate_text_color(patch_rgb)
                patch_gray = cv2.cvtColor(patch_rgb, cv2.COLOR_RGB2GRAY)

                est_font_size = max(8, int(round(bh * 0.78)))
                scored_fonts: list[dict[str, Any]] = []
                for f in fonts:
                    best_f_score = 0.0
                    best_sz = est_font_size
                    for sz in (max(6, est_font_size - 2), est_font_size, est_font_size + 2):
                        score = _score_font_candidate(patch_gray, text, f["path"], sz)
                        if score > best_f_score:
                            best_f_score = score
                            best_sz = sz
                    scored_fonts.append({"font": f["name"], "path": f["path"], "score": best_f_score, "matched_size_px": best_sz})
                scored_fonts.sort(key=lambda s: s["score"], reverse=True)

                best_font = scored_fonts[0] if scored_fonts else None
                detections.append({
                    "id": f"text_{idx + 1:03d}",
                    "text": text,
                    "ocr_confidence": round(ocr_conf, 3),
                    "bbox": {"x": x1, "y": y1, "width": bw, "height": bh},
                    "estimated_font_size_px": best_font["matched_size_px"] if best_font else est_font_size,
                    "estimated_line_height_px": bh,
                    "estimated_alignment": "left" if x1 < img_w * 0.35 else ("center" if x1 + bw / 2 < img_w * 0.65 else "right"),
                    "color_hex": rgb_to_hex(fg_rgb),
                    "background_hex": rgb_to_hex(bg_rgb),
                    "font_candidates": scored_fonts[:5],
                    "best_candidate": best_font,
                    "uncertainty_note": (
                        "Verify exact font family visually; system font matching is approximate."
                        if not best_font or best_font["score"] < 0.75
                        else "High-confidence local font match."
                    ),
                })

    output = {
        "schema_version": "1.0.0",
        "ocr_engine": "rapidocr_onnxruntime" if _HAS_RAPIDOCR else "unavailable",
        "canvas": {"width": img_w, "height": img_h},
        "text_elements": detections,
    }
    if output_path:
        save_json(output, output_path)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract text and match installed fonts.")
    parser.add_argument("image", help="Path to reference image")
    parser.add_argument("--out", "-o", default="typography.json", help="Output JSON path")
    args = parser.parse_args()
    res = analyze_typography(args.image, args.out)
    print(f"Detected {len(res['text_elements'])} text elements -> {args.out}")


if __name__ == "__main__":
    main()
