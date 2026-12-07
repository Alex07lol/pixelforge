"""Universal Screenshot & Window Capture Adapters for PixelForge V2."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from adapters.base import CaptureAdapter
from screenshot import capture_screenshot


class PlaywrightCaptureAdapter(CaptureAdapter):
    """Browser capture adapter using Playwright at device_scale_factor=1."""

    def capture(self, target: str, output_path: str | Path, width: int, height: int) -> dict[str, Any]:
        return capture_screenshot(target, output_path, width, height, wait_ms=200)


class NativeWindowCaptureAdapter(CaptureAdapter):
    """OS-specific native client-area window capture (excludes window chrome where supported)."""

    def capture(self, target: str, output_path: str | Path, width: int, height: int) -> dict[str, Any]:
        import os
        if os.name != "nt":
            raise RuntimeError("Native window capture is currently implemented for Windows only; use framebuffer hook on Linux/macOS.")
        import ctypes
        from ctypes import wintypes
        from PIL import ImageGrab

        user32 = ctypes.windll.user32
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass

        hwnd = user32.FindWindowW(None, target)
        if not hwnd:
            raise RuntimeError(f"Window with title '{target}' not found.")

        rect = wintypes.RECT()
        if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
            raise RuntimeError("Failed to query client rectangle.")
        pt_tl = wintypes.POINT(rect.left, rect.top)
        pt_br = wintypes.POINT(rect.right, rect.bottom)
        user32.ClientToScreen(hwnd, ctypes.byref(pt_tl))
        user32.ClientToScreen(hwnd, ctypes.byref(pt_br))

        shot = ImageGrab.grab(bbox=(pt_tl.x, pt_tl.y, pt_br.x, pt_br.y))
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        shot.save(out)
        aw, ah = shot.size
        return {
            "target": target,
            "output_path": str(out),
            "requested": {"width": width, "height": height},
            "actual": {"width": aw, "height": ah},
            "dimension_match": (aw == width and ah == height),
        }
