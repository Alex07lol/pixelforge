"""Rust Platform Adapters (rustc custom, egui/eframe, iced, Slint, GTK4-rs, Tauri) for PixelForge V2.2."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from PIL import Image

from adapters.base import AdapterCapability, AdapterCertification, PlatformAdapter
from adapters.web import WebAdapter
from common import ensure_dir


def _hex_to_rgb_tuple(hex_str: str | None, default: tuple[int, int, int] = (0, 0, 0)) -> tuple[int, int, int]:
    if not hex_str or not hex_str.startswith("#") or len(hex_str) < 7:
        return default
    return int(hex_str[1:3], 16), int(hex_str[3:5], 16), int(hex_str[5:7], 16)


class RustAdapter(PlatformAdapter):
    """Generates native Rust UI code (egui / iced / slint / gtk4 / tauri / rust_custom) from UI-IR."""

    def __init__(self, framework: str = "rust_custom") -> None:
        self._framework = framework if framework.startswith("rust_") else f"rust_{framework}"

    @property
    def capability(self) -> AdapterCapability:
        is_custom = self._framework == "rust_custom"
        prims = {
            "fill_rect": "native",
            "rounded_rect": "native" if self._framework in ("rust_egui", "rust_slint", "rust_tauri") else "approximated",
            "stroke_rect": "native",
            "draw_text": "native" if not is_custom else "unsupported",
            "gradient_rect": "native" if self._framework in ("rust_tauri", "rust_slint") else "approximated",
            "shadow": "native" if self._framework in ("rust_tauri", "rust_egui") else "unsupported",
            "transparency": "native",
        }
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
            adapter_id=self._framework,
            language="rust",
            framework=self._framework,
            detection=True,
            implementation=True,
            native_widgets=self._framework in ("rust_egui", "rust_iced", "rust_slint", "rust_gtk4"),
            custom_rendering=True,
            build_support=True,
            runtime_support=is_custom,
            screenshot_capture=is_custom,
            source_mapping=True,
            auto_repair=is_custom,
            status="Fully tested" if is_custom else "Partially tested",
            primitive_support=prims,
            certification=cert,
            notes="rust_custom compiles and renders via rustc; egui/iced/slint/gtk4/tauri emit framework-native projects.",
        )

    def generate_from_ir(self, ui_ir: dict[str, Any], output_dir: str | Path) -> dict[str, Any]:
        self.negotiate_ui_ir(ui_ir)
        out = ensure_dir(output_dir)
        canvas = ui_ir["canvas"]
        w, h = int(canvas["width"]), int(canvas["height"])
        bg_r, bg_g, bg_b = _hex_to_rgb_tuple(canvas.get("background_hex"), (240, 240, 240))

        if self._framework == "rust_tauri":
            # Preserve Tauri Rust shell and emit web frontend into dist/ or src/
            fe_dir = ensure_dir(out / "frontend")
            web_res = WebAdapter("html_css").generate_from_ir(ui_ir, fe_dir)
            return {"entry_file": web_res["entry_file"], "framework": "rust_tauri"}

        if self._framework == "rust_egui":
            return self._emit_egui(ui_ir, out, w, h)
        if self._framework == "rust_iced":
            return self._emit_iced(ui_ir, out, w, h)
        if self._framework == "rust_slint":
            return self._emit_slint(ui_ir, out, w, h)
        if self._framework == "rust_gtk4":
            return self._emit_gtk4(ui_ir, out, w, h)

        # Standalone rustc renderer
        rect_lines = []
        for el in sorted(ui_ir.get("elements", []), key=lambda e: e.get("z_order", 0)):
            bx = el["bbox"]
            r, g, b = _hex_to_rgb_tuple(el.get("solid_color_hex"), (200, 200, 200))
            rect_lines.append(
                f"    // pf_id={el['id']}\n"
                f"    fill_rect(&mut buf, {w}, {h}, {bx['x']}, {bx['y']}, {bx['width']}, {bx['height']}, [{r}, {g}, {b}]);"
            )
            br = el.get("border")
            if br and br.get("thickness", 0) > 0:
                br_r, br_g, br_b = _hex_to_rgb_tuple(br.get("color_hex"), (0, 0, 0))
                t = int(br["thickness"])
                rect_lines.append(
                    f"    // pf_border={el['id']}\n"
                    f"    stroke_rect(&mut buf, {w}, {h}, {bx['x']}, {bx['y']}, {bx['width']}, {bx['height']}, {t}, [{br_r}, {br_g}, {br_b}]);"
                )

        rs_src = f"""use std::fs::File;
use std::io::{{BufWriter, Write}};

fn fill_rect(buf: &mut [u8], cw: usize, ch: usize, x: usize, y: usize, w: usize, h: usize, rgb: [u8; 3]) {{
    for py in y..y.saturating_add(h).min(ch) {{
        for px in x..x.saturating_add(w).min(cw) {{
            let idx = (py * cw + px) * 3;
            buf[idx] = rgb[0];
            buf[idx + 1] = rgb[1];
            buf[idx + 2] = rgb[2];
        }}
    }}
}}

#[allow(dead_code)]
fn stroke_rect(buf: &mut [u8], cw: usize, ch: usize, x: usize, y: usize, w: usize, h: usize, t: usize, rgb: [u8; 3]) {{
    fill_rect(buf, cw, ch, x, y, w, t, rgb);
    if h > t {{ fill_rect(buf, cw, ch, x, y + h - t, w, t, rgb); }}
    fill_rect(buf, cw, ch, x, y, t, h, rgb);
    if w > t {{ fill_rect(buf, cw, ch, x + w - t, y, t, h, rgb); }}
}}

fn main() {{
    let mut buf = vec![0u8; {w} * {h} * 3];
    fill_rect(&mut buf, {w}, {h}, 0, 0, {w}, {h}, [{bg_r}, {bg_g}, {bg_b}]);
{chr(10).join(rect_lines)}
    let out_path = std::env::args().nth(1).unwrap_or_else(|| "render.ppm".to_string());
    let file = File::create(out_path).expect("create output");
    let mut writer = BufWriter::new(file);
    writeln!(writer, "P6\\n{w} {h}\\n255").unwrap();
    writer.write_all(&buf).unwrap();
}}
"""
        main_rs = out / "main.rs"
        main_rs.write_text(rs_src, encoding="utf-8")
        return {"entry_file": str(main_rs), "framework": self._framework}

    def _emit_egui(self, ui_ir: dict[str, Any], out: Path, w: int, h: int) -> dict[str, Any]:
        src_dir = ensure_dir(out / "src")
        if not (out / "Cargo.toml").exists():
            (out / "Cargo.toml").write_text(
                '[package]\nname = "pixelforge_egui"\nversion = "0.1.0"\nedition = "2021"\n\n'
                '[dependencies]\neframe = "0.28"\n',
                encoding="utf-8",
            )
        draw_calls = []
        for el in sorted(ui_ir.get("elements", []), key=lambda e: e.get("z_order", 0)):
            bx = el["bbox"]
            r, g, b = _hex_to_rgb_tuple(el.get("solid_color_hex"), (200, 200, 200))
            rad = float((el.get("corner_radii") or {}).get("top_left", 0))
            draw_calls.append(
                f"        // pf_id={el['id']}\n"
                f"        let rect_{el['id']} = egui::Rect::from_min_size(egui::pos2({bx['x']}.0, {bx['y']}.0), egui::vec2({bx['width']}.0, {bx['height']}.0));\n"
                f"        painter.rect_filled(rect_{el['id']}, {rad}, egui::Color32::from_rgb({r}, {g}, {b}));"
            )
        src = f"""use eframe::egui;

pub struct PixelForgeApp;

impl eframe::App for PixelForgeApp {{
    fn update(&mut self, ctx: &egui::Context, _frame: &mut eframe::Frame) {{
        egui::CentralPanel::default().frame(egui::Frame::none()).show(ctx, |ui| {{
            let painter = ui.painter();
{chr(10).join(draw_calls)}
        }});
    }}
}}

fn main() -> eframe::Result<()> {{
    let opts = eframe::NativeOptions {{
        viewport: egui::ViewportBuilder::default().with_inner_size([{w}.0, {h}.0]),
        ..Default::default()
    }};
    eframe::run_native("PixelForge egui", opts, Box::new(|_| Ok(Box::new(PixelForgeApp))))
}}
"""
        entry = src_dir / "main.rs"
        entry.write_text(src, encoding="utf-8")
        return {"entry_file": str(entry), "framework": "rust_egui"}

    def _emit_iced(self, ui_ir: dict[str, Any], out: Path, w: int, h: int) -> dict[str, Any]:
        src_dir = ensure_dir(out / "src")
        widgets = []
        for el in sorted(ui_ir.get("elements", []), key=lambda e: e.get("z_order", 0)):
            text = (el.get("text") or el["id"]).replace('"', '\\"')
            widgets.append(f'        // pf_id={el["id"]}\n        column = column.push(button("{text}").width({el["bbox"]["width"]}).height({el["bbox"]["height"]}));')
        src = f"""use iced::widget::{{button, column, Column}};
use iced::{{Element, Length, Size}};

pub fn view() -> Element<'static, ()> {{
    let _dims = Size::new({w}.0, {h}.0);
    let mut column = Column::new();
{chr(10).join(widgets)}
    column.width(Length::Fixed({w}.0)).height(Length::Fixed({h}.0)).into()
}}
"""
        entry = src_dir / "main.rs"
        entry.write_text(src, encoding="utf-8")
        return {"entry_file": str(entry), "framework": "rust_iced"}

    def _emit_slint(self, ui_ir: dict[str, Any], out: Path, w: int, h: int) -> dict[str, Any]:
        ui_dir = ensure_dir(out / "ui")
        rects = []
        for el in sorted(ui_ir.get("elements", []), key=lambda e: e.get("z_order", 0)):
            bx = el["bbox"]
            col = el.get("solid_color_hex") or "#CCCCCC"
            rad = (el.get("corner_radii") or {}).get("top_left", 0)
            rects.append(
                f"    // pf_id={el['id']}\n"
                f"    Rectangle {{ x: {bx['x']}px; y: {bx['y']}px; width: {bx['width']}px; height: {bx['height']}px; background: {col}; border-radius: {rad}px; }}"
            )
        slint_src = f"""export component AppWindow inherits Window {{
    width: {w}px;
    height: {h}px;
{chr(10).join(rects)}
}}
"""
        entry = ui_dir / "app.slint"
        entry.write_text(slint_src, encoding="utf-8")
        return {"entry_file": str(entry), "framework": "rust_slint"}

    def _emit_gtk4(self, ui_ir: dict[str, Any], out: Path, w: int, h: int) -> dict[str, Any]:
        src_dir = ensure_dir(out / "src")
        puts = []
        for el in sorted(ui_ir.get("elements", []), key=lambda e: e.get("z_order", 0)):
            bx = el["bbox"]
            label = (el.get("text") or el["id"]).replace('"', '\\"')
            puts.append(f'    // pf_id={el["id"]}\n    let w_{el["id"]} = gtk4::Button::with_label("{label}");\n    fixed.put(&w_{el["id"]}, {bx["x"]}.0, {bx["y"]}.0);')
        src = f"""use gtk4::prelude::*;

pub fn build_ui(app: &gtk4::Application) {{
    let win = gtk4::ApplicationWindow::builder().application(app).default_width({w}).default_height({h}).build();
    let fixed = gtk4::Fixed::new();
{chr(10).join(puts)}
    win.set_child(Some(&fixed));
    win.present();
}}
"""
        entry = src_dir / "main.rs"
        entry.write_text(src, encoding="utf-8")
        return {"entry_file": str(entry), "framework": "rust_gtk4"}

    def build_and_capture(
        self,
        project_dir: str | Path,
        output_png: str | Path,
        width: int,
        height: int,
    ) -> dict[str, Any]:
        if self._framework != "rust_custom":
            raise NotImplementedError(f"{self._framework} runtime capture requires external Cargo GUI build.")
        proj = Path(project_dir)
        main_rs = proj / "main.rs"
        exe_path = proj / "pixelforge_rust_render.exe"
        ppm_path = proj / "render.ppm"
        res = subprocess.run(["rustc", str(main_rs), "-o", str(exe_path)], capture_output=True, text=True)
        if res.returncode != 0 and "link.exe" in (res.stderr or ""):
            res = subprocess.run(
                ["rustc", "+stable-x86_64-pc-windows-gnu", str(main_rs), "-o", str(exe_path)],
                capture_output=True,
                text=True,
            )
        if res.returncode != 0:
            raise subprocess.CalledProcessError(res.returncode, res.args, output=res.stdout, stderr=res.stderr)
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
