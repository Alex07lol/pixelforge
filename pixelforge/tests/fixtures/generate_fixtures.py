"""Deterministic synthetic UI fixture generator for PixelForge tests."""

from __future__ import annotations

from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


def _load_default_font(size: int) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    for candidate in (
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def make_flat_ui_640x480(
    out_path: str | Path,
    shift_button_x: int = 0,
    bg_color: tuple[int, int, int] = (242, 244, 248),
    remove_badge: bool = False,
    border_radius: int = 8,
) -> Path:
    """Create a 640x480 flat UI with sidebar, 1px separators, card, button, and small badge."""
    img = Image.new("RGB", (640, 480), bg_color)
    draw = ImageDraw.Draw(img)

    # Sidebar
    draw.rectangle([0, 0, 159, 479], fill=(28, 34, 48))
    # 1px vertical separator
    draw.line([(160, 0), (160, 479)], fill=(200, 206, 218), width=1)

    # Header bar + 1px horizontal separator
    draw.rectangle([161, 0, 639, 59], fill=(255, 255, 255))
    draw.line([(161, 60), (639, 60)], fill=(210, 214, 224), width=1)

    # Card with rounded corners & border
    draw.rounded_rectangle([200, 100, 580, 320], radius=border_radius, fill=(255, 255, 255), outline=(190, 198, 212), width=2)

    # Primary button (optionally shifted)
    bx = 230 + shift_button_x
    draw.rounded_rectangle([bx, 240, bx + 140, 284], radius=6, fill=(37, 99, 235))

    # Small badge
    if not remove_badge:
        draw.rectangle([520, 120, 556, 140], fill=(16, 185, 129))

    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    img.save(p)
    return p


def make_gradient_ui(out_path: str | Path, flatten_gradient: bool = False) -> Path:
    """Create a 400x300 UI with a horizontal linear gradient header and radial gradient card."""
    arr = np.full((300, 400, 3), 245, dtype=np.uint8)
    if flatten_gradient:
        arr[20:100, 20:380] = np.array([90, 100, 200], dtype=np.uint8)
    else:
        xs = np.linspace(0.0, 1.0, 360, dtype=np.float32)
        for c, (c0, c1) in enumerate([(30, 160), (64, 90), (220, 240)]):
            row = np.round(c0 + xs * (c1 - c0)).astype(np.uint8)
            arr[20:100, 20:380, c] = row[None, :]

    # Bottom panel with vertical gradient
    ys = np.linspace(0.0, 1.0, 140, dtype=np.float32)
    for c, (c0, c1) in enumerate([(20, 45), (30, 60), (50, 95)]):
        col = np.round(c0 + ys * (c1 - c0)).astype(np.uint8)
        arr[130:270, 20:380, c] = col[:, None]

    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr, mode="RGB").save(p)
    return p


def make_typography_ui(out_path: str | Path, font_size: int = 24) -> Path:
    """Create a 480x240 UI with crisp multi-line typography."""
    img = Image.new("RGB", (480, 240), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    f_title = _load_default_font(font_size)
    f_body = _load_default_font(max(10, font_size - 8))
    draw.text((32, 36), "PixelForge Dashboard", fill=(17, 24, 39), font=f_title)
    draw.text((32, 92), "Exact visual reconstruction", fill=(75, 85, 99), font=f_body)
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    img.save(p)
    return p


def make_overlapping_transparency_shadow_ui(out_path: str | Path) -> Path:
    """Create a 400x300 RGBA UI with overlapping cards, drop shadow, and semi-transparent overlay."""
    base = Image.new("RGBA", (400, 300), (235, 240, 248, 255))

    # Shadow layer
    shadow = Image.new("RGBA", (400, 300), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    sdraw.rounded_rectangle([54, 58, 234, 218], radius=10, fill=(0, 0, 0, 90))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=6))
    base = Image.alpha_composite(base, shadow)

    # Back card
    draw = ImageDraw.Draw(base)
    draw.rounded_rectangle([50, 50, 230, 210], radius=10, fill=(255, 255, 255, 255))

    # Overlapping semi-transparent front card
    overlay = Image.new("RGBA", (400, 300), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    odraw.rounded_rectangle([160, 100, 350, 250], radius=10, fill=(37, 99, 235, 190))
    base = Image.alpha_composite(base, overlay)

    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    base.save(p)
    return p


if __name__ == "__main__":
    fixtures_dir = Path(__file__).resolve().parent
    make_flat_ui_640x480(fixtures_dir / "flat_640x480.png")
    make_gradient_ui(fixtures_dir / "gradients_400x300.png")
    make_typography_ui(fixtures_dir / "typography_480x240.png")
    make_overlapping_transparency_shadow_ui(fixtures_dir / "overlap_shadow_400x300.png")
    print("Generated fixtures in", fixtures_dir)
