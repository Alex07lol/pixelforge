"""Universal Application Screenshot Capture Registry (Windows, Linux, macOS, Playwright) for PixelForge V2.2."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image

from adapters.base import CaptureAdapter
from screenshot import capture_screenshot


def _capture_metadata(
    target: str,
    out_path: Path,
    req_w: int,
    req_h: int,
    act_w: int,
    act_h: int,
    method: str,
    dpr: float = 1.0,
) -> dict[str, Any]:
    return {
        "target": target,
        "output_path": str(out_path),
        "requested": {"width": int(req_w), "height": int(req_h)},
        "actual": {"width": int(act_w), "height": int(act_h)},
        "client_area": {"width": int(act_w), "height": int(act_h)},
        "window_identity": target,
        "display_scaling": dpr,
        "device_pixel_ratio": dpr,
        "capture_method": method,
        "os": platform.system().lower(),
        "capture_success": True,
        "dimension_match": (int(act_w) == int(req_w) and int(act_h) == int(req_h)),
    }


class PlaywrightCaptureAdapter(CaptureAdapter):
    """Browser capture adapter using Playwright at device_scale_factor=1."""

    def capture(self, target: str, output_path: str | Path, width: int, height: int) -> dict[str, Any]:
        res = capture_screenshot(target, output_path, width, height, wait_ms=250)
        return _capture_metadata(
            target,
            Path(res["output_path"]),
            width,
            height,
            res["actual"]["width"],
            res["actual"]["height"],
            method="playwright_chromium",
            dpr=1.0,
        )


class WindowsCaptureAdapter(CaptureAdapter):
    """Windows client-area window capture using Win32 GetClientRect + ClientToScreen (DPI-aware)."""

    def capture(self, target: str, output_path: str | Path, width: int, height: int) -> dict[str, Any]:
        if os.name != "nt":
            raise RuntimeError("WindowsCaptureAdapter requires Windows.")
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
            raise RuntimeError(f"Window '{target}' not found.")

        rect = wintypes.RECT()
        if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
            raise RuntimeError("GetClientRect failed.")
        pt_tl = wintypes.POINT(rect.left, rect.top)
        pt_br = wintypes.POINT(rect.right, rect.bottom)
        user32.ClientToScreen(hwnd, ctypes.byref(pt_tl))
        user32.ClientToScreen(hwnd, ctypes.byref(pt_br))

        shot = ImageGrab.grab(bbox=(pt_tl.x, pt_tl.y, pt_br.x, pt_br.y))
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        shot.save(out)
        aw, ah = shot.size
        return _capture_metadata(target, out, width, height, aw, ah, method="win32_client_area")


class LinuxCaptureAdapter(CaptureAdapter):
    """Linux window/display capture (X11 import/xwd or Wayland grim/portal note)."""

    def capture(self, target: str, output_path: str | Path, width: int, height: int) -> dict[str, Any]:
        if os.environ.get("WAYLAND_DISPLAY") and not shutil.which("grim"):
            raise RuntimeError("Wayland restricts arbitrary window capture; install 'grim' or use application framebuffer output.")
        tool = shutil.which("import") or shutil.which("scrot")
        if not tool:
            raise RuntimeError("No Linux capture CLI ('import' or 'scrot') found on PATH.")
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([tool, "-window", target, str(out)], check=True, capture_output=True, text=True)
        with Image.open(out) as img:
            aw, ah = img.size
        return _capture_metadata(target, out, width, height, aw, ah, method=f"linux_{Path(tool).name}")


class MacOSCaptureAdapter(CaptureAdapter):
    """macOS window capture via screencapture (requires Screen Recording permission)."""

    def capture(self, target: str, output_path: str | Path, width: int, height: int) -> dict[str, Any]:
        if platform.system().lower() != "darwin":
            raise RuntimeError("MacOSCaptureAdapter requires macOS.")
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        res = subprocess.run(["screencapture", "-x", "-o", str(out)], capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"macOS screencapture failed (check Screen Recording permissions): {res.stderr}")
        with Image.open(out) as img:
            aw, ah = img.size
        return _capture_metadata(target, out, width, height, aw, ah, method="macos_screencapture")


def get_native_capture_adapter() -> CaptureAdapter:
    """Return the OS-appropriate native capture adapter."""
    sys_name = platform.system().lower()
    if sys_name == "windows":
        return WindowsCaptureAdapter()
    if sys_name == "linux":
        return LinuxCaptureAdapter()
    if sys_name == "darwin":
        return MacOSCaptureAdapter()
    raise RuntimeError(f"Unsupported OS for native window capture: {sys_name}")


# Backward-compatible alias
NativeWindowCaptureAdapter = WindowsCaptureAdapter
