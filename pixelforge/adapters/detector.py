"""Automatic Project & Technology Detector for PixelForge V2."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from common import load_json


def _read_text_safe(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return ""


def detect_project(project_dir: str | Path) -> dict[str, Any]:
    """Inspect a project directory and determine language, framework, build system, and adapter."""
    root = Path(project_dir).resolve()
    if not root.exists():
        raise FileNotFoundError(f"Project directory not found: {root}")

    indicators: list[str] = []

    # 1. Minecraft & Java detection
    mcmod = list(root.rglob("mcmod.info"))
    fabric_mod = list(root.rglob("fabric.mod.json"))
    mods_toml = list(root.rglob("mods.toml"))
    pom = root / "pom.xml"
    gradle = root / "build.gradle"
    gradle_kts = root / "build.gradle.kts"
    java_files = [p for p in root.rglob("*.java") if "target" not in p.parts and "build" not in p.parts]

    if mcmod or fabric_mod or mods_toml:
        build_sys = "gradle" if (gradle.exists() or gradle_kts.exists()) else ("maven" if pom.exists() else "unknown")
        if mcmod:
            indicators.append("mcmod.info")
            mc_info = _read_text_safe(mcmod[0])
            mc_ver = "1.8.9" if "1.8.9" in mc_info else "legacy"
            return {
                "language": "java",
                "framework": "minecraft_forge_legacy",
                "minecraft_version": mc_ver,
                "mod_loader": "forge",
                "adapter_id": "minecraft_1_8_9_forge",
                "rendering_engine": "lwjgl_opengl_guiscreen",
                "build_system": build_sys,
                "entry_point": str(java_files[0]) if java_files else None,
                "indicators": indicators,
                "capture_strategy": "minecraft_client_hook",
            }
        if fabric_mod:
            indicators.append("fabric.mod.json")
            return {
                "language": "java",
                "framework": "minecraft_fabric_modern",
                "mod_loader": "fabric",
                "adapter_id": "minecraft_modern",
                "rendering_engine": "minecraft_guigraphics",
                "build_system": build_sys,
                "entry_point": str(java_files[0]) if java_files else None,
                "indicators": indicators,
                "capture_strategy": "minecraft_client_hook",
            }
        indicators.append("mods.toml")
        return {
            "language": "java",
            "framework": "minecraft_forge_modern",
            "mod_loader": "forge",
            "adapter_id": "minecraft_modern",
            "rendering_engine": "minecraft_guigraphics",
            "build_system": build_sys,
            "entry_point": str(java_files[0]) if java_files else None,
            "indicators": indicators,
            "capture_strategy": "minecraft_client_hook",
        }

    if pom.exists() or gradle.exists() or gradle_kts.exists() or java_files:
        build_sys = "maven" if pom.exists() else ("gradle" if (gradle.exists() or gradle_kts.exists()) else "javac")
        combined_java = "\n".join(_read_text_safe(jf) for jf in java_files[:15])
        if pom.exists():
            combined_java += "\n" + _read_text_safe(pom)
        if gradle.exists():
            combined_java += "\n" + _read_text_safe(gradle)

        if "javafx." in combined_java or "openjfx" in combined_java:
            fw, ad_id, render = "javafx", "java_fx", "javafx_scene_graph"
        elif "org.eclipse.swt" in combined_java:
            fw, ad_id, render = "swt", "java_swt", "native_swt"
        elif "org.lwjgl" in combined_java:
            fw, ad_id, render = "lwjgl", "java_native", "opengl"
        else:
            fw, ad_id, render = "java_swing", "java_native", "swing_java2d"

        return {
            "language": "java",
            "framework": fw,
            "adapter_id": ad_id,
            "rendering_engine": render,
            "build_system": build_sys,
            "entry_point": str(java_files[0]) if java_files else None,
            "indicators": [build_sys, f"{len(java_files)} .java files"],
            "capture_strategy": "java_offscreen_or_window",
        }

    # 2. Rust detection
    cargo = root / "Cargo.toml"
    tauri_conf = list(root.rglob("tauri.conf.json"))
    rs_files = [p for p in root.rglob("*.rs") if "target" not in p.parts]
    if cargo.exists() or tauri_conf or rs_files:
        cargo_txt = _read_text_safe(cargo) if cargo.exists() else ""
        if tauri_conf or "tauri" in cargo_txt:
            return {
                "language": "rust",
                "framework": "tauri",
                "adapter_id": "rust_tauri",
                "rendering_engine": "webview_plus_rust_shell",
                "build_system": "cargo",
                "entry_point": str(tauri_conf[0]) if tauri_conf else str(cargo),
                "indicators": ["Cargo.toml", "tauri.conf.json"] if tauri_conf else ["Cargo.toml"],
                "capture_strategy": "playwright_or_webview",
            }
        for crate, fw_name, ad_id in (
            ("egui", "egui", "rust_egui"),
            ("eframe", "egui", "rust_egui"),
            ("iced", "iced", "rust_iced"),
            ("slint", "slint", "rust_slint"),
            ("gtk4", "gtk4_rs", "rust_gtk4"),
        ):
            if crate in cargo_txt:
                return {
                    "language": "rust",
                    "framework": fw_name,
                    "adapter_id": ad_id,
                    "rendering_engine": f"native_{fw_name}",
                    "build_system": "cargo",
                    "entry_point": str(rs_files[0]) if rs_files else str(cargo),
                    "indicators": ["Cargo.toml", crate],
                    "capture_strategy": "native_framebuffer_or_window",
                }
        return {
            "language": "rust",
            "framework": "rust_custom",
            "adapter_id": "rust_custom",
            "rendering_engine": "rust_native",
            "build_system": "cargo" if cargo.exists() else "rustc",
            "entry_point": str(rs_files[0]) if rs_files else None,
            "indicators": ["Cargo.toml" if cargo.exists() else "*.rs"],
            "capture_strategy": "native_framebuffer_or_window",
        }

    # 3. C / C++ detection
    cmake = root / "CMakeLists.txt"
    makefile = root / "Makefile"
    vcxproj = list(root.glob("*.vcxproj"))
    cpp_files = [p for p in root.rglob("*") if p.suffix.lower() in (".cpp", ".cc", ".cxx", ".c", ".hpp", ".h") and "build" not in p.parts]
    if cmake.exists() or makefile.exists() or vcxproj or cpp_files:
        txt = (_read_text_safe(cmake) if cmake.exists() else "") + "\n" + "\n".join(_read_text_safe(f) for f in cpp_files[:10])
        if "QWidget" in txt or "Qt6" in txt or "Qt5" in txt:
            fw, ad_id = "qt", "cpp_qt"
        elif "ImGui" in txt or "imgui.h" in txt:
            fw, ad_id = "dear_imgui", "cpp_imgui"
        elif "SDL" in txt:
            fw, ad_id = "sdl", "cpp_sdl"
        else:
            fw, ad_id = "cpp_custom", "cpp_custom"
        return {
            "language": "cpp",
            "framework": fw,
            "adapter_id": ad_id,
            "rendering_engine": fw,
            "build_system": "cmake" if cmake.exists() else ("msbuild" if vcxproj else "g++"),
            "entry_point": str(cpp_files[0]) if cpp_files else None,
            "indicators": [p.name for p in (cmake, makefile) if p.exists()] + [f"{len(cpp_files)} C/C++ files"],
            "capture_strategy": "native_framebuffer_or_window",
        }

    # 4. Web detection
    pkg = root / "package.json"
    if pkg.exists():
        data = load_json(pkg)
        deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
        if "react" in deps or "next" in deps:
            fw, ad_id = "react", "web_react"
        elif "vue" in deps or "nuxt" in deps:
            fw, ad_id = "vue", "web_vue"
        elif "svelte" in deps or "@sveltejs/kit" in deps:
            fw, ad_id = "svelte", "web_svelte"
        else:
            fw, ad_id = "web_js", "web_html"
        return {
            "language": "javascript_typescript",
            "framework": fw,
            "adapter_id": ad_id,
            "rendering_engine": "dom_browser",
            "build_system": "npm",
            "entry_point": str(pkg),
            "indicators": ["package.json", fw],
            "capture_strategy": "playwright",
        }

    html_files = list(root.glob("*.html"))
    if html_files:
        return {
            "language": "html_css",
            "framework": "html_css",
            "adapter_id": "web_html",
            "rendering_engine": "dom_browser",
            "build_system": "static",
            "entry_point": str(html_files[0]),
            "indicators": [html_files[0].name],
            "capture_strategy": "playwright",
        }

    return {
        "language": "unknown",
        "framework": "unknown",
        "adapter_id": "unknown",
        "rendering_engine": "unknown",
        "build_system": "unknown",
        "entry_point": None,
        "indicators": [],
        "capture_strategy": "none",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Detect language, UI framework, and PixelForge adapter for a project.")
    parser.add_argument("project_dir", help="Path to target project directory")
    args = parser.parse_args()
    print(json.dumps(detect_project(args.project_dir), indent=2))


if __name__ == "__main__":
    main()
