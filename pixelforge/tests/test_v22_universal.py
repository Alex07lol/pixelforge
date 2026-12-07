"""PixelForge V2.2 Universal Adapter, Certification, C++ g++, UI-IR, and Multi-Harness Installer Tests."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from adapters.cpp_native import CppNativeAdapter
from adapters.detector import detect_project
from adapters.java_native import JavaNativeAdapter
from adapters.registry import create_default_registry
from adapters.rust import RustAdapter
from adapters.web import WebAdapter
from component_mapper import build_component_map, build_repair_tasks
from install_skill import HARNESS_TARGETS, install_for_harness
from layer_comparator import compare_layers
from pipeline.orchestration import run_analyze, run_verify
from recursive_verifier import run_recursive_verification
from ui_ir import negotiate_capabilities, validate_ui_ir


def _sample_ref(out_path: Path) -> Path:
    img = Image.new("RGB", (320, 240), (24, 26, 32))
    draw = ImageDraw.Draw(img)
    draw.rectangle([20, 20, 180, 120], fill=(40, 44, 54))
    draw.rectangle([90, 150, 229, 193], fill=(37, 99, 235))
    img.save(out_path)
    return out_path


def test_ui_ir_validation_and_capability_negotiation() -> None:
    with pytest.raises(ValueError):
        validate_ui_ir({"schema_version": "0.1"})
    with pytest.raises(ValueError):
        validate_ui_ir({
            "schema_version": "2.2.0",
            "canvas": {"width": 100, "height": 100},
            "coordinate_system": {"origin": "top_left", "units": "logical_px", "scale_factor": 1.0},
            "elements": [
                {"id": "a", "bbox": {"x": 0, "y": 0, "width": 10, "height": 10}, "drawing_primitives": []},
                {"id": "a", "bbox": {"x": 0, "y": 0, "width": 10, "height": 10}, "drawing_primitives": []},
            ],
        })

    ir = {
        "schema_version": "2.2.0",
        "canvas": {"width": 100, "height": 100, "background_hex": "#000000"},
        "coordinate_system": {"origin": "top_left", "units": "logical_px", "scale_factor": 1.0},
        "elements": [{
            "id": "el_1",
            "bbox": {"x": 0, "y": 0, "width": 20, "height": 20},
            "drawing_primitives": [{"primitive": "fill_rect"}],
            "shadow": {"css": "0 2px 4px #000"},
        }],
    }
    validate_ui_ir(ir)
    neg = negotiate_capabilities(ir, {"fill_rect": "native", "shadow": "unsupported"})
    assert neg["compatible"] is False
    assert any("shadow" in lim for lim in neg["limitations"])


def test_registry_consistency_and_planned_adapters_blocked(tmp_path: Path) -> None:
    reg = create_default_registry()
    caps = reg.list_capabilities()
    ids = [c["adapter_id"] for c in caps]
    assert len(ids) == len(set(ids))

    # Planned adapters must not silently succeed
    wpf = reg.get("dotnet_wpf")
    with pytest.raises(NotImplementedError):
        wpf.generate_from_ir({}, tmp_path)


def test_web_react_vue_svelte_and_rust_java_framework_codegen(tmp_path: Path) -> None:
    ref = _sample_ref(tmp_path / "ref.png")
    work = tmp_path / "work"
    run_analyze(ref, work, mode="demo")
    ir = json.loads((work / "ui-ir.json").read_text(encoding="utf-8"))

    r_react = WebAdapter("react").generate_from_ir(ir, tmp_path / "react")
    assert Path(r_react["entry_file"]).name == "PixelForgeView.tsx"
    r_vue = WebAdapter("vue").generate_from_ir(ir, tmp_path / "vue")
    assert Path(r_vue["entry_file"]).name == "PixelForgeView.vue"
    r_svelte = WebAdapter("svelte").generate_from_ir(ir, tmp_path / "svelte")
    assert Path(r_svelte["entry_file"]).name == "PixelForgeView.svelte"

    assert Path(RustAdapter("rust_egui").generate_from_ir(ir, tmp_path / "egui")["entry_file"]).exists()
    assert Path(RustAdapter("rust_iced").generate_from_ir(ir, tmp_path / "iced")["entry_file"]).exists()
    assert Path(RustAdapter("rust_slint").generate_from_ir(ir, tmp_path / "slint")["entry_file"]).suffix == ".slint"
    assert Path(RustAdapter("rust_tauri").generate_from_ir(ir, tmp_path / "tauri")["entry_file"]).name == "index.html"

    assert Path(JavaNativeAdapter("javafx").generate_from_ir(ir, tmp_path / "jfx")["entry_file"]).name == "PixelForgeFxApp.java"
    assert Path(JavaNativeAdapter("swt").generate_from_ir(ir, tmp_path / "swt")["entry_file"]).name == "PixelForgeSwtApp.java"


def test_cpp_native_gpp_compile_capture_defect_and_repair(tmp_path: Path) -> None:
    if not shutil.which("g++"):
        return

    ref = _sample_ref(tmp_path / "ref.png")
    work = tmp_path / "work"
    run_analyze(ref, work, mode="demo")
    ir = json.loads((work / "ui-ir.json").read_text(encoding="utf-8"))

    cpp_proj = tmp_path / "cpp_proj"
    adapter = CppNativeAdapter("cpp_custom")
    res = adapter.generate_from_ir(ir, cpp_proj)
    cpp_file = Path(res["entry_file"])
    assert cpp_file.exists()

    cap_good = adapter.build_and_capture(cpp_proj, tmp_path / "cpp_good.png", 320, 240)
    assert cap_good["dimension_match"] is True
    cmp_good = compare_layers(ref, tmp_path / "cpp_good.png", tmp_path / "cmp_good")
    assert cmp_good["metrics"]["ssim"] > 0.99

    # Introduce colour defect
    orig = cpp_file.read_text(encoding="utf-8")
    broken = orig.replace("37, 99, 235", "230, 30, 30")
    assert broken != orig
    cpp_file.write_text(broken, encoding="utf-8")

    adapter.build_and_capture(cpp_proj, tmp_path / "cpp_bad.png", 320, 240)
    summary = run_verify(ref, tmp_path / "cpp_bad.png", work, project_dir=cpp_proj, tracked_files=[cpp_file])
    assert summary["metrics"]["mae"] > cmp_good["metrics"]["mae"]
    assert (work / "repair-tasks.json").exists()

    # Repair back
    cpp_file.write_text(orig, encoding="utf-8")
    adapter.build_and_capture(cpp_proj, tmp_path / "cpp_rep.png", 320, 240)
    cmp_rep = compare_layers(ref, tmp_path / "cpp_rep.png", tmp_path / "cmp_rep")
    assert cmp_rep["metrics"]["mae"] < summary["metrics"]["mae"]


def test_multi_harness_skill_installer(tmp_path: Path) -> None:
    res = install_for_harness("all", tmp_path)
    assert len(res["installed"]) == len(HARNESS_TARGETS)
    assert (tmp_path / ".agents" / "skills" / "pixelforge" / "SKILL.md").exists()
    assert (tmp_path / ".claude" / "skills" / "pixelforge" / "SKILL.md").exists()
    assert (tmp_path / ".codex" / "skills" / "pixelforge" / "SKILL.md").exists()
    assert (tmp_path / ".cursor" / "rules" / "pixelforge.mdc").exists()
    assert (tmp_path / ".freebuff" / "skills" / "pixelforge" / "SKILL.md").exists()
    assert (tmp_path / ".clinerules" / "pixelforge.md").exists()
    assert (tmp_path / ".windsurf" / "rules" / "pixelforge.md").exists()
