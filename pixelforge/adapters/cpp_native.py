"""C/C++ Native Adapters (g++ Custom Renderer, Dear ImGui, Qt Widgets, SDL/OpenGL) & Planned Stubs."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from PIL import Image

from adapters.base import AdapterCapability, AdapterCertification, PlatformAdapter
from common import ensure_dir


def _hex_to_rgb(hex_str: str | None, default: tuple[int, int, int] = (0, 0, 0)) -> tuple[int, int, int]:
    if not hex_str or not hex_str.startswith("#") or len(hex_str) < 7:
        return default
    return int(hex_str[1:3], 16), int(hex_str[3:5], 16), int(hex_str[5:7], 16)


class CppNativeAdapter(PlatformAdapter):
    """Generates C++ custom renderer (compilable via g++), Dear ImGui, Qt Widgets, or SDL/OpenGL code."""

    def __init__(self, framework: str = "cpp_custom") -> None:
        self._framework = framework

    @property
    def capability(self) -> AdapterCapability:
        is_custom = self._framework == "cpp_custom"
        aid = {
            "cpp_custom": "cpp_custom",
            "dear_imgui": "cpp_imgui",
            "qt": "cpp_qt",
            "sdl": "cpp_sdl",
        }.get(self._framework, "cpp_custom")
        cert = AdapterCertification(
            detection=True,
            ui_ir_compatibility=True,
            code_generation=True,
            compilation=is_custom,
            runtime_execution=is_custom,
            screenshot_capture=is_custom,
            visual_comparison=is_custom,
            defect_detection=is_custom,
            source_mapping=True,
            targeted_repair=is_custom,
            regression_recovery=is_custom,
        )
        return AdapterCapability(
            adapter_id=aid,
            language="cpp",
            framework=self._framework,
            detection=True,
            implementation=True,
            native_widgets=self._framework == "qt",
            custom_rendering=True,
            build_support=True,
            runtime_support=is_custom,
            screenshot_capture=is_custom,
            source_mapping=True,
            auto_repair=is_custom,
            status="Fully tested" if is_custom else "Partially tested",
            primitive_support={
                "fill_rect": "native",
                "rounded_rect": "native" if self._framework in ("dear_imgui", "qt") else "approximated",
                "stroke_rect": "native",
                "draw_text": "native" if not is_custom else "unsupported",
            },
            certification=cert,
            notes="cpp_custom compiles with g++ and captures exact PPM/PNG; ImGui/Qt/SDL emit native C++ code.",
        )

    def generate_from_ir(self, ui_ir: dict[str, Any], output_dir: str | Path) -> dict[str, Any]:
        self.negotiate_ui_ir(ui_ir)
        out = ensure_dir(output_dir)
        canvas = ui_ir["canvas"]
        w, h = int(canvas["width"]), int(canvas["height"])
        bg_r, bg_g, bg_b = _hex_to_rgb(canvas.get("background_hex"), (240, 240, 240))

        if self._framework == "dear_imgui":
            return self._emit_imgui(ui_ir, out)
        if self._framework == "qt":
            return self._emit_qt(ui_ir, out, w, h)
        if self._framework == "sdl":
            return self._emit_sdl(ui_ir, out, w, h)

        draws = []
        for el in sorted(ui_ir.get("elements", []), key=lambda e: e.get("z_order", 0)):
            bx = el["bbox"]
            r, g, b = _hex_to_rgb(el.get("solid_color_hex"), (200, 200, 200))
            draws.append(
                f"    // pf_id={el['id']}\n"
                f"    fill_rect(buf, {w}, {h}, {bx['x']}, {bx['y']}, {bx['width']}, {bx['height']}, {r}, {g}, {b});"
            )
        src = f"""#include <cstdint>
#include <fstream>
#include <vector>
#include <algorithm>

void fill_rect(std::vector<uint8_t>& buf, int cw, int ch, int x, int y, int w, int h, uint8_t r, uint8_t g, uint8_t b) {{
    for (int py = std::max(0, y); py < std::min(ch, y + h); ++py) {{
        for (int px = std::max(0, x); px < std::min(cw, x + w); ++px) {{
            size_t idx = static_cast<size_t>((py * cw + px) * 3);
            buf[idx] = r; buf[idx + 1] = g; buf[idx + 2] = b;
        }}
    }}
}}

int main(int argc, char** argv) {{
    std::vector<uint8_t> buf(static_cast<size_t>({w} * {h} * 3), 0);
    fill_rect(buf, {w}, {h}, 0, 0, {w}, {h}, {bg_r}, {bg_g}, {bg_b});
{chr(10).join(draws)}
    const char* out_path = argc > 1 ? argv[1] : "cpp_render.ppm";
    std::ofstream os(out_path, std::ios::binary);
    os << "P6\\n{w} {h}\\n255\\n";
    os.write(reinterpret_cast<const char*>(buf.data()), static_cast<std::streamsize>(buf.size()));
    return 0;
}}
"""
        entry = out / "main.cpp"
        entry.write_text(src, encoding="utf-8")
        return {"entry_file": str(entry), "framework": "cpp_custom"}

    def _emit_imgui(self, ui_ir: dict[str, Any], out: Path) -> dict[str, Any]:
        draws = []
        for el in sorted(ui_ir.get("elements", []), key=lambda e: e.get("z_order", 0)):
            bx = el["bbox"]
            r, g, b = _hex_to_rgb(el.get("solid_color_hex"), (200, 200, 200))
            draws.append(
                f'    // pf_id={el["id"]}\n'
                f'    draw_list->AddRectFilled(ImVec2({bx["x"]}.0f, {bx["y"]}.0f), ImVec2({bx["x"] + bx["width"]}.0f, {bx["y"] + bx["height"]}.0f), IM_COL32({r}, {g}, {b}, 255));'
            )
        src = '#include "imgui.h"\n\nvoid RenderPixelForgeUI() {\n    ImDrawList* draw_list = ImGui::GetWindowDrawList();\n' + "\n".join(draws) + "\n}\n"
        entry = out / "pixelforge_imgui.cpp"
        entry.write_text(src, encoding="utf-8")
        return {"entry_file": str(entry), "framework": "dear_imgui"}

    def _emit_qt(self, ui_ir: dict[str, Any], out: Path, w: int, h: int) -> dict[str, Any]:
        draws = []
        for el in sorted(ui_ir.get("elements", []), key=lambda e: e.get("z_order", 0)):
            bx = el["bbox"]
            r, g, b = _hex_to_rgb(el.get("solid_color_hex"), (200, 200, 200))
            draws.append(f'        // pf_id={el["id"]}\n        p.fillRect({bx["x"]}, {bx["y"]}, {bx["width"]}, {bx["height"]}, QColor({r}, {g}, {b}));')
        src = f"""#include <QPainter>
#include <QWidget>

class PixelForgeWidget : public QWidget {{
public:
    explicit PixelForgeWidget(QWidget* parent = nullptr) : QWidget(parent) {{ setFixedSize({w}, {h}); }}
protected:
    void paintEvent(QPaintEvent*) override {{
        QPainter p(this);
{chr(10).join(draws)}
    }}
}};
"""
        entry = out / "pixelforge_qt.cpp"
        entry.write_text(src, encoding="utf-8")
        return {"entry_file": str(entry), "framework": "qt"}

    def _emit_sdl(self, ui_ir: dict[str, Any], out: Path, w: int, h: int) -> dict[str, Any]:
        draws = []
        for el in sorted(ui_ir.get("elements", []), key=lambda e: e.get("z_order", 0)):
            bx = el["bbox"]
            r, g, b = _hex_to_rgb(el.get("solid_color_hex"), (200, 200, 200))
            draws.append(
                f'    // pf_id={el["id"]}\n'
                f'    SDL_SetRenderDrawColor(ren, {r}, {g}, {b}, 255);\n'
                f'    SDL_Rect r_{el["id"]} = {{{bx["x"]}, {bx["y"]}, {bx["width"]}, {bx["height"]}}};\n'
                f'    SDL_RenderFillRect(ren, &r_{el["id"]});'
            )
        src = f'#include <SDL2/SDL.h>\n\nvoid render_ui(SDL_Renderer* ren) {{\n    int _w = {w}, _h = {h};\n' + "\n".join(draws) + "\n}\n"
        entry = out / "pixelforge_sdl.cpp"
        entry.write_text(src, encoding="utf-8")
        return {"entry_file": str(entry), "framework": "sdl"}

    def build_and_capture(
        self,
        project_dir: str | Path,
        output_png: str | Path,
        width: int,
        height: int,
    ) -> dict[str, Any]:
        if self._framework != "cpp_custom":
            raise NotImplementedError(f"{self._framework} requires external Qt/ImGui/SDL SDK for capture.")
        proj = Path(project_dir)
        cpp_file = proj / "main.cpp"
        exe_path = proj / "pixelforge_cpp_render.exe"
        ppm_path = proj / "cpp_render.ppm"
        cmd = ["g++", "-std=c++17", "-O2", "-static", str(cpp_file), "-o", str(exe_path)]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            subprocess.run(["g++", "-std=c++17", "-O2", str(cpp_file), "-o", str(exe_path)], check=True, capture_output=True, text=True)
        subprocess.run([str(exe_path), str(ppm_path)], check=True, capture_output=True, text=True)
        out_png = Path(output_png)
        out_png.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(ppm_path) as img:
            img.convert("RGB").save(out_png)
            actual_w, actual_h = img.size
        return {
            "output_path": str(out_png),
            "actual": {"width": actual_w, "height": actual_h},
            "dimension_match": (actual_w == width and actual_h == height),
        }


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
            build_support=False,
            runtime_support=False,
            screenshot_capture=False,
            source_mapping=False,
            auto_repair=False,
            status="Planned",
            notes="Extensible registry placeholder; not yet implemented or verified.",
        )

    def generate_from_ir(self, ui_ir: dict[str, Any], output_dir: str | Path) -> dict[str, Any]:
        raise NotImplementedError(f"Adapter '{self._id}' is currently Planned and not yet implemented.")
