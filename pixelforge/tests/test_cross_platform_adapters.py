"""Cross-Platform Adapter & UI-IR Integration Tests (Web, Rust, Java Swing, Minecraft 1.8.9)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

from adapters.detector import detect_project
from adapters.java_native import JavaNativeAdapter
from adapters.minecraft import MinecraftLegacy189Adapter, MinecraftModernAdapter
from adapters.registry import create_default_registry
from adapters.rust import RustAdapter
from adapters.web import WebAdapter
from component_mapper import build_component_map, locate_repair_target
from layer_comparator import compare_layers
from pipeline.orchestration import run_analyze
from recursive_verifier import run_recursive_verification
from ui_ir import build_ui_ir, scale_bbox


def _make_cross_platform_ref(out_path: Path) -> Path:
    img = Image.new("RGB", (320, 240), (24, 26, 32))
    draw = ImageDraw.Draw(img)
    # Card
    draw.rectangle([20, 20, 180, 120], fill=(40, 44, 54))
    # Button
    draw.rectangle([90, 150, 229, 193], fill=(37, 99, 235))
    img.save(out_path)
    return out_path


def test_project_detector_across_languages(tmp_path: Path) -> None:
    # 1. Minecraft 1.8.9 Forge
    mc189 = tmp_path / "mc189"
    (mc189 / "src" / "main" / "resources").mkdir(parents=True)
    (mc189 / "build.gradle").write_text("minecraft { version = '1.8.9-11.15.1.2318' }", encoding="utf-8")
    (mc189 / "src" / "main" / "resources" / "mcmod.info").write_text('[{"mcversion": "1.8.9"}]', encoding="utf-8")
    d_mc = detect_project(mc189)
    assert d_mc["adapter_id"] == "minecraft_1_8_9_forge"
    assert d_mc["minecraft_version"] == "1.8.9"

    # 2. Modern Fabric
    fab = tmp_path / "fab"
    fab.mkdir()
    (fab / "fabric.mod.json").write_text('{"id": "demo"}', encoding="utf-8")
    assert detect_project(fab)["adapter_id"] == "minecraft_modern"

    # 3. Rust egui
    rs_egui = tmp_path / "rs_egui"
    rs_egui.mkdir()
    (rs_egui / "Cargo.toml").write_text('[dependencies]\neframe = "0.28"\negui = "0.28"', encoding="utf-8")
    assert detect_project(rs_egui)["adapter_id"] == "rust_egui"

    # 4. Rust Tauri
    rs_tauri = tmp_path / "rs_tauri"
    (rs_tauri / "src-tauri").mkdir(parents=True)
    (rs_tauri / "Cargo.toml").write_text('[dependencies]\ntauri = "2.0"', encoding="utf-8")
    (rs_tauri / "src-tauri" / "tauri.conf.json").write_text("{}", encoding="utf-8")
    assert detect_project(rs_tauri)["adapter_id"] == "rust_tauri"

    # 5. Java Swing
    jswing = tmp_path / "jswing"
    jswing.mkdir()
    (jswing / "Main.java").write_text("import javax.swing.*;\npublic class Main {}", encoding="utf-8")
    assert detect_project(jswing)["framework"] == "java_swing"

    # 6. C++ Dear ImGui
    cpp_dir = tmp_path / "cpp_imgui"
    cpp_dir.mkdir()
    (cpp_dir / "CMakeLists.txt").write_text("project(Demo)\n# imgui.h", encoding="utf-8")
    assert detect_project(cpp_dir)["framework"] == "dear_imgui"

    # 7. React
    react_dir = tmp_path / "react_app"
    react_dir.mkdir()
    (react_dir / "package.json").write_text('{"dependencies":{"react":"18.3.0"}}', encoding="utf-8")
    assert detect_project(react_dir)["adapter_id"] == "web_react"


def test_ui_ir_and_coordinate_scaling(tmp_path: Path) -> None:
    ref = _make_cross_platform_ref(tmp_path / "ref.png")
    work = tmp_path / "work"
    run_analyze(ref, work, mode="demo")
    ir = build_ui_ir(work)
    assert ir["canvas"]["width"] == 320
    assert ir["canvas"]["height"] == 240
    assert len(ir["elements"]) >= 2

    scaled = scale_bbox({"x": 100, "y": 50, "width": 80, "height": 40}, scale_factor=2.0, gui_scale=2)
    assert scaled == {"x": 100, "y": 50, "width": 80, "height": 40}


def test_java_swing_real_compile_capture_defect_and_repair(tmp_path: Path) -> None:
    if not shutil.which("javac") or not shutil.which("java"):
        return

    ref = _make_cross_platform_ref(tmp_path / "ref.png")
    work = tmp_path / "work"
    run_analyze(ref, work, mode="demo")
    ir = json.loads((work / "ui-ir.json").read_text(encoding="utf-8"))

    java_proj = tmp_path / "java_proj"
    adapter = JavaNativeAdapter("java_swing")
    res = adapter.generate_from_ir(ir, java_proj)
    java_file = Path(res["entry_file"])
    assert java_file.exists()

    cap_good = adapter.build_and_capture(java_proj, tmp_path / "swing_good.png", 320, 240)
    assert cap_good["dimension_match"] is True
    cmp_good = compare_layers(ref, tmp_path / "swing_good.png", tmp_path / "cmp_good")

    # Introduce controlled 6px shift on button in Java source
    orig_src = java_file.read_text(encoding="utf-8")
    broken_src = orig_src.replace("setBounds(90, 150,", "setBounds(96, 150,")
    assert broken_src != orig_src
    java_file.write_text(broken_src, encoding="utf-8")

    adapter.build_and_capture(java_proj, tmp_path / "swing_bad.png", 320, 240)
    cmp_bad = compare_layers(ref, tmp_path / "swing_bad.png", tmp_path / "cmp_bad")
    assert cmp_bad["metrics"]["mae"] > cmp_good["metrics"]["mae"]

    diag = run_recursive_verification(
        ref, tmp_path / "swing_bad.png", tmp_path / "diag", regions_json_path=work / "regions.json"
    )
    assert len(diag["clusters"]) >= 1

    cmap = build_component_map(work / "elements.json", java_proj)
    mapped_java = [m for m in cmap["mappings"] if m["source_file"] and m["source_file"].endswith(".java")]
    assert len(mapped_java) >= 1

    # Repair back to exact coordinate
    java_file.write_text(orig_src, encoding="utf-8")
    adapter.build_and_capture(java_proj, tmp_path / "swing_repaired.png", 320, 240)
    cmp_rep = compare_layers(ref, tmp_path / "swing_repaired.png", tmp_path / "cmp_rep")
    assert cmp_rep["metrics"]["mae"] < cmp_bad["metrics"]["mae"]


def test_rust_native_real_compile_capture_defect_and_repair(tmp_path: Path) -> None:
    if not shutil.which("rustc"):
        return

    ref = _make_cross_platform_ref(tmp_path / "ref.png")
    work = tmp_path / "work"
    run_analyze(ref, work, mode="demo")
    ir = json.loads((work / "ui-ir.json").read_text(encoding="utf-8"))

    rust_proj = tmp_path / "rust_proj"
    adapter = RustAdapter("rust_custom")
    res = adapter.generate_from_ir(ir, rust_proj)
    rs_file = Path(res["entry_file"])
    assert rs_file.exists()

    cap_good = adapter.build_and_capture(rust_proj, tmp_path / "rust_good.png", 320, 240)
    assert cap_good["dimension_match"] is True
    cmp_good = compare_layers(ref, tmp_path / "rust_good.png", tmp_path / "cmp_good")
    assert cmp_good["metrics"]["ssim"] > 0.99

    # Introduce deliberate colour defect in Rust source
    orig_src = rs_file.read_text(encoding="utf-8")
    broken_src = orig_src.replace("[37, 99, 235]", "[220, 40, 40]")
    assert broken_src != orig_src
    rs_file.write_text(broken_src, encoding="utf-8")

    adapter.build_and_capture(rust_proj, tmp_path / "rust_bad.png", 320, 240)
    cmp_bad = compare_layers(ref, tmp_path / "rust_bad.png", tmp_path / "cmp_bad")
    assert cmp_bad["metrics"]["mae"] > cmp_good["metrics"]["mae"]

    cmap = build_component_map(work / "elements.json", rust_proj)
    mapped_rs = [m for m in cmap["mappings"] if m["source_file"] and m["source_file"].endswith(".rs")]
    assert len(mapped_rs) >= 1

    # Repair colour back
    rs_file.write_text(orig_src, encoding="utf-8")
    adapter.build_and_capture(rust_proj, tmp_path / "rust_repaired.png", 320, 240)
    cmp_rep = compare_layers(ref, tmp_path / "rust_repaired.png", tmp_path / "cmp_rep")
    assert cmp_rep["metrics"]["mae"] < cmp_bad["metrics"]["mae"]


def test_minecraft_189_and_modern_codegen_and_mapping(tmp_path: Path) -> None:
    ref = _make_cross_platform_ref(tmp_path / "ref.png")
    work = tmp_path / "work"
    run_analyze(ref, work, mode="demo")
    ir = json.loads((work / "ui-ir.json").read_text(encoding="utf-8"))

    mc_dir = tmp_path / "mc_189_proj"
    mc189 = MinecraftLegacy189Adapter()
    r1 = mc189.generate_from_ir(ir, mc_dir)
    txt189 = Path(r1["entry_file"]).read_text(encoding="utf-8")
    assert "GuiScreen" in txt189
    assert "ScaledResolution" in txt189
    assert "GuiButton" in txt189

    cmap = build_component_map(work / "elements.json", mc_dir)
    assert any(m["status"] == "mapped" for m in cmap["mappings"])

    mc_mod = MinecraftModernAdapter()
    r2 = mc_mod.generate_from_ir(ir, tmp_path / "mc_modern_proj")
    assert "GuiGraphics" in Path(r2["entry_file"]).read_text(encoding="utf-8")


def test_web_adapter_and_capabilities_cli(tmp_path: Path) -> None:
    ref = _make_cross_platform_ref(tmp_path / "ref.png")
    work = tmp_path / "work"
    run_analyze(ref, work, mode="demo")
    ir = json.loads((work / "ui-ir.json").read_text(encoding="utf-8"))

    web_proj = tmp_path / "web_proj"
    web = WebAdapter("html_css")
    res = web.generate_from_ir(ir, web_proj)
    assert Path(res["entry_file"]).exists()

    caps = create_default_registry().list_capabilities()
    assert len(caps) >= 15

    proc = subprocess.run(
        [sys.executable, "-m", "pixelforge", "capabilities"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "minecraft_1_8_9_forge" in proc.stdout
