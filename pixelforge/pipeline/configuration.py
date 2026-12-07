"""Configuration loader, validator, and dependency checker for PixelForge V2."""

from __future__ import annotations

import copy
import sys
from pathlib import Path
from typing import Any

from common import load_json

DEFAULT_CONFIG: dict[str, Any] = {
    "schema_version": "2.0.0",
    "mode": "demo",
    "project": {
        "framework": "auto",
        "entry_url": None,
        "output_dir": "./reconstruction",
    },
    "decomposition": {
        "max_depth": 3,
        "min_region_size_px": 4,
        "upscale_factor": 2.0,
    },
    "verification": {
        "device_scale_factor": 1,
        "overlay_alpha": 0.5,
        "thresholds": {
            "max_mae": 2.0,
            "min_ssim": 0.985,
            "max_delta_e_mean": 1.5,
            "min_edge_f1": 0.95,
        },
    },
    "repair": {
        "enabled": True,
        "max_iterations": 20,
        "max_attempts_per_element": 5,
        "minimum_improvement": 0.001,
    },
}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def validate_config(cfg: dict[str, Any]) -> dict[str, Any]:
    """Validate configuration values and raise ValueError on invalid fields."""
    if cfg.get("mode") not in ("demo", "production", "improve"):
        raise ValueError(f"Invalid mode '{cfg.get('mode')}'; expected demo, production, or improve.")

    decomp = cfg.get("decomposition", {})
    if int(decomp.get("max_depth", 0)) < 1:
        raise ValueError("decomposition.max_depth must be >= 1")
    if int(decomp.get("min_region_size_px", 0)) < 1:
        raise ValueError("decomposition.min_region_size_px must be >= 1")
    if float(decomp.get("upscale_factor", 0)) <= 0:
        raise ValueError("decomposition.upscale_factor must be > 0")

    ver = cfg.get("verification", {})
    if int(ver.get("device_scale_factor", 1)) != 1:
        raise ValueError("verification.device_scale_factor must be 1 for 1:1 pixel fidelity")
    alpha = float(ver.get("overlay_alpha", 0.5))
    if not (0.0 <= alpha <= 1.0):
        raise ValueError("verification.overlay_alpha must be between 0.0 and 1.0")

    th = ver.get("thresholds", {})
    if float(th.get("max_mae", 0)) < 0:
        raise ValueError("thresholds.max_mae must be >= 0")
    if not (-1.0 <= float(th.get("min_ssim", 0)) <= 1.0):
        raise ValueError("thresholds.min_ssim must be in [-1.0, 1.0]")

    rep = cfg.get("repair", {})
    if int(rep.get("max_iterations", 1)) < 1:
        raise ValueError("repair.max_iterations must be >= 1")
    return cfg


def load_config(config_path: str | Path | None = None) -> dict[str, Any]:
    """Load configuration from JSON file merged over defaults and validate it."""
    if config_path is None:
        return validate_config(copy.deepcopy(DEFAULT_CONFIG))
    raw = load_json(config_path)
    merged = _deep_merge(DEFAULT_CONFIG, raw)
    return validate_config(merged)


def check_environment() -> dict[str, Any]:
    """Check Python version and required/optional dependencies without fabricating availability."""
    py_ok = sys.version_info >= (3, 10)
    status: dict[str, bool] = {}
    for mod in ("numpy", "cv2", "PIL", "rapidocr_onnxruntime", "playwright", "fontTools"):
        try:
            __import__(mod)
            status[mod] = True
        except ImportError:
            status[mod] = False
    return {
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "python_supported": py_ok,
        "required_ok": py_ok and status["numpy"] and status["cv2"] and status["PIL"],
        "dependencies": status,
    }
