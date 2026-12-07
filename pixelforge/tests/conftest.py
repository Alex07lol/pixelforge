"""Pytest configuration adding pixelforge/scripts to sys.path."""

import sys
from pathlib import Path

PKG_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PKG_DIR / "scripts"
for p in (str(PKG_DIR), str(SCRIPTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)
