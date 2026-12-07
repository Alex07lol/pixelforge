"""C/C++ Native Adapter (Qt, Dear ImGui, SDL, OpenGL/Custom) & Planned Platform Stubs."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from adapters.base import AdapterCapability, PlatformAdapter
from common import ensure_dir


class CppNativeAdapter(PlatformAdapter):
    """Generates C++ custom/ImGui/Qt rendering code from UI-IR."""

    def __init__(self, framework: str = "cpp_custom") -> None:
        self._framework = framework

    @property
    def capability(self) -> AdapterCapability:
        return AdapterCapability(
            adapter_id="cpp_native",
            language="cpp",
            framework=self._framework,
            detection=True,
            implementation=True,
            native_widgets=self._framework == "qt",
            custom_rendering=True,
            screenshot_capture=False,
            source_mapping=True,
            auto_repair=False,
            status="Experimental",
            notes="Generates C++ / ImGui draw primitives; live window capture depends on project build target.",
        )

    def generate_from_ir(self, ui_ir: dict[str, Any], output_dir: str | Path) -> dict[str, Any]:
        out = ensure_dir(output_dir)
        draw_calls = []
        for el in sorted(ui_ir.get("elements", []), key=lambda e: e.get("z_order", 0)):
            bx = el["bbox"]
            draw_calls.append(
                f'    // pf_id={el["id"]}\n'
                f'    draw_list->AddRectFilled(ImVec2({bx["x"]}.0f, {bx["y"]}.0f), ImVec2({bx["x"] + bx["width"]}.0f, {bx["y"] + bx["height"]}.0f), IM_COL32(200, 200, 200, 255));'
            )
        src = f"""// PixelForge Generated C++ / Dear ImGui UI
#include "imgui.h"

void RenderPixelForgeUI() {{
    ImDrawList* draw_list = ImGui::GetWindowDrawList();
{chr(10).join(draw_calls)}
}}
"""
        out_file = out / "pixelforge_ui.cpp"
        out_file.write_text(src, encoding="utf-8")
        return {"entry_file": str(out_file), "framework": self._framework}


class PlannedPlatformAdapter(PlatformAdapter):
    """Explicit placeholder for future platforms (WPF, WinUI, Avalonia, Android Compose, SwiftUI)."""

    def __init__(self, adapter_id: str, language: str, framework: str) -> None:
        self._id = adapter_id
        self._lang = language
        self._fw = framework

    @property
    def capability(self) -> AdapterCapability:
        return AdapterCapability(
            adapter_id=self._id,
            language=self._lang,
            framework=self._fw,
            detection=False,
            implementation=False,
            native_widgets=False,
            custom_rendering=False,
            screenshot_capture=False,
            source_mapping=False,
            auto_repair=False,
            status="Planned",
            notes="Extensible registry placeholder; not yet implemented or verified.",
        )

    def generate_from_ir(self, ui_ir: dict[str, Any], output_dir: str | Path) -> dict[str, Any]:
        raise NotImplementedError(f"Adapter '{self._id}' is currently Planned and not yet implemented.")
