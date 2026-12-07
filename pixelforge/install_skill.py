"""Universal Multi-Harness Skill Installer for PixelForge V2.2.

Supports Antigravity, Claude Code, Codex, Cursor, Windsurf, Cline, FreeBuff, DeepSeek, and generic AGENTS.md / .agents/skills harnesses.
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Any

HARNESS_TARGETS: dict[str, str] = {
    "antigravity": ".agents/skills/pixelforge",
    "claude-code": ".claude/skills/pixelforge",
    "codex": ".codex/skills/pixelforge",
    "cursor": ".cursor/skills/pixelforge",
    "windsurf": ".windsurf/skills/pixelforge",
    "cline": ".cline/skills/pixelforge",
    "freebuff": ".freebuff/skills/pixelforge",
    "deepseek": ".agents/skills/pixelforge",
    "generic": ".agents/skills/pixelforge",
}

_COPY_ITEMS = [
    "SKILL.md",
    "pyproject.toml",
    "__init__.py",
    "__main__.py",
    "agents",
    "adapters",
    "pipeline",
    "schemas",
    "scripts",
    "docs",
    "examples",
]


def _copy_skill_tree(src_root: Path, dst_root: Path) -> None:
    if dst_root.resolve() == src_root.resolve():
        return
    dst_root.mkdir(parents=True, exist_ok=True)
    for item in _COPY_ITEMS:
        s = src_root / item
        d = dst_root / item
        if not s.exists():
            continue
        if s.is_dir():
            shutil.copytree(s, d, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        else:
            shutil.copy2(s, d)


def install_for_harness(
    harness: str,
    target_root: str | Path,
    source_root: str | Path | None = None,
) -> dict[str, Any]:
    """Install PixelForge skill files and harness-specific rule wrappers into target_root."""
    src = Path(source_root).resolve() if source_root else Path(__file__).resolve().parent
    root = Path(target_root).resolve()
    root.mkdir(parents=True, exist_ok=True)

    harnesses = list(HARNESS_TARGETS.keys()) if harness == "all" else [harness]
    installed: list[dict[str, str]] = []
    copied_dirs: set[Path] = set()

    for h in harnesses:
        if h not in HARNESS_TARGETS:
            raise ValueError(f"Unknown harness '{h}'. Supported: {sorted(HARNESS_TARGETS)} or 'all'.")
        rel_dir = HARNESS_TARGETS[h]
        dst = root / rel_dir
        if dst not in copied_dirs:
            _copy_skill_tree(src, dst)
            copied_dirs.add(dst)

        # Harness-specific rule wrappers for rule-based agents (Cursor, Windsurf, Cline)
        if h == "cursor":
            mdc_dir = root / ".cursor" / "rules"
            mdc_dir.mkdir(parents=True, exist_ok=True)
            (mdc_dir / "pixelforge.mdc").write_text(
                "---\ndescription: PixelForge pixel-accurate cross-platform UI reconstruction\nalwaysApply: false\n---\n\n"
                "Read and follow `.cursor/skills/pixelforge/SKILL.md` whenever reconstructing a UI from a reference image.\n",
                encoding="utf-8",
            )
        elif h == "windsurf":
            ws_dir = root / ".windsurf" / "rules"
            ws_dir.mkdir(parents=True, exist_ok=True)
            (ws_dir / "pixelforge.md").write_text(
                "# PixelForge Skill\n\nFollow `.windsurf/skills/pixelforge/SKILL.md` for UI reconstruction.\n",
                encoding="utf-8",
            )
        elif h == "cline":
            cl_dir = root / ".clinerules"
            cl_dir.mkdir(parents=True, exist_ok=True)
            (cl_dir / "pixelforge.md").write_text(
                "# PixelForge Skill\n\nFollow `.cline/skills/pixelforge/SKILL.md` for UI reconstruction.\n",
                encoding="utf-8",
            )

        installed.append({"harness": h, "path": str(dst)})

    return {"target_root": str(root), "installed": installed}


def main() -> None:
    parser = argparse.ArgumentParser(description="Install PixelForge skill for AI coding harnesses.")
    parser.add_argument(
        "--harness",
        default="all",
        choices=sorted(list(HARNESS_TARGETS.keys()) + ["all"]),
        help="Target AI coding harness",
    )
    parser.add_argument("--target", default=".", help="Target workspace or home directory")
    args = parser.parse_args()
    res = install_for_harness(args.harness, args.target)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
