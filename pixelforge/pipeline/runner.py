"""Unified CLI Runner for PixelForge V2 (`python -m pixelforge ...`)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Ensure scripts/ is importable when invoked as `python -m pixelforge`
_PKG_DIR = Path(__file__).resolve().parent.parent
_SCRIPTS_DIR = _PKG_DIR / "scripts"
for _p in (str(_PKG_DIR), str(_SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from adapters.detector import detect_project  # noqa: E402
from adapters.registry import create_default_registry  # noqa: E402
from install_skill import HARNESS_TARGETS, install_for_harness  # noqa: E402
from pipeline.configuration import check_environment  # noqa: E402
from pipeline.orchestration import run_analyze, run_report, run_verify  # noqa: E402
from ui_ir import build_ui_ir  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pixelforge", description="PixelForge V2 Unified Pipeline Runner")
    sub = parser.add_subparsers(dest="command", required=True)

    p_analyze = sub.add_parser("analyze", help="Analyze and decompose a reference UI image")
    p_analyze.add_argument("image", help="Path to reference image")
    p_analyze.add_argument("--out", "-o", default="pixelforge_work", help="Working directory")
    p_analyze.add_argument("--mode", choices=["demo", "production", "improve"], default=None)
    p_analyze.add_argument("--config", default=None, help="Optional pixelforge.config.json")

    p_verify = sub.add_parser("verify", help="Compare reconstruction against reference and diagnose mismatches")
    p_verify.add_argument("reference", help="Path to original reference image")
    p_verify.add_argument("reconstruction", help="Path to rendered screenshot")
    p_verify.add_argument("--out", "-o", default="pixelforge_work", help="Working directory")
    p_verify.add_argument("--project", default=None, help="Optional frontend project directory for component mapping")
    p_verify.add_argument("--config", default=None, help="Optional pixelforge.config.json")
    p_verify.add_argument("--track", action="append", default=[], help="Source file(s) to snapshot for rollback")

    p_report = sub.add_parser("report", help="Print consolidated verification report from a work directory")
    p_report.add_argument("work_dir", help="Path to PixelForge work directory")

    sub.add_parser("doctor", help="Check Python version and optional/required dependencies")

    p_detect = sub.add_parser("detect", help="Detect language, UI framework, and adapter for a project")
    p_detect.add_argument("project_dir", help="Path to target project directory")

    sub.add_parser("capabilities", help="List all registered platform adapters and their verified status")

    p_ir = sub.add_parser("ui-ir", help="Build platform-independent ui-ir.json from a work directory")
    p_ir.add_argument("work_dir", help="Path to PixelForge work directory")

    p_inst = sub.add_parser("install-skill", help="Install PixelForge skill into Antigravity, Claude Code, Codex, Cursor, FreeBuff, DeepSeek, etc.")
    p_inst.add_argument("--harness", default="all", choices=sorted(list(HARNESS_TARGETS.keys()) + ["all"]))
    p_inst.add_argument("--target", default=".", help="Target workspace or home directory")

    args = parser.parse_args(argv)
    if args.command == "doctor":
        print(json.dumps(check_environment(), indent=2))
        return 0
    if args.command == "install-skill":
        print(json.dumps(install_for_harness(args.harness, args.target), indent=2))
        return 0
    if args.command == "detect":
        print(json.dumps(detect_project(args.project_dir), indent=2))
        return 0
    if args.command == "capabilities":
        print(json.dumps(create_default_registry().list_capabilities(), indent=2))
        return 0
    if args.command == "ui-ir":
        ir = build_ui_ir(args.work_dir)
        print(json.dumps({"elements": len(ir["elements"]), "canvas": ir["canvas"]}, indent=2))
        return 0
    if args.command == "analyze":
        res = run_analyze(args.image, args.out, mode=args.mode, config_path=args.config)
        print(json.dumps(res, indent=2))
        return 0
    if args.command == "verify":
        res = run_verify(
            args.reference,
            args.reconstruction,
            args.out,
            project_dir=args.project,
            config_path=args.config,
            tracked_files=args.track or None,
        )
        print(json.dumps(res, indent=2))
        return 0 if res["quality_gate"]["status"] == "PASS" else 2
    if args.command == "report":
        res = run_report(args.work_dir)
        print(json.dumps(res, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
