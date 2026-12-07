"""Java Native Platform Adapter (Java Swing / Java2D / JavaFX) for PixelForge V2."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from PIL import Image

from adapters.base import AdapterCapability, PlatformAdapter
from common import ensure_dir


def _hex_to_rgb(hex_str: str | None, default: tuple[int, int, int] = (0, 0, 0)) -> tuple[int, int, int]:
    if not hex_str or not hex_str.startswith("#") or len(hex_str) < 7:
        return default
    return int(hex_str[1:3], 16), int(hex_str[3:5], 16), int(hex_str[5:7], 16)


class JavaNativeAdapter(PlatformAdapter):
    """Generates real Java Swing / Java2D applications from UI-IR, compiles with javac, and captures PNG."""

    def __init__(self, framework: str = "java_swing") -> None:
        self._framework = framework

    @property
    def capability(self) -> AdapterCapability:
        is_swing = self._framework == "java_swing"
        return AdapterCapability(
            adapter_id="java_native",
            language="java",
            framework=self._framework,
            detection=True,
            implementation=True,
            native_widgets=True,
            custom_rendering=True,
            screenshot_capture=is_swing,
            source_mapping=True,
            auto_repair=is_swing,
            status="Fully tested" if is_swing else "Partially tested",
            notes="Compiles real Swing JPanel/JButton with javac and renders offscreen BufferedImage at exact canvas size.",
        )

    def generate_from_ir(self, ui_ir: dict[str, Any], output_dir: str | Path) -> dict[str, Any]:
        out = ensure_dir(output_dir)
        canvas = ui_ir["canvas"]
        w, h = int(canvas["width"]), int(canvas["height"])
        bg_r, bg_g, bg_b = _hex_to_rgb(canvas.get("background_hex"), (240, 240, 240))

        comp_lines = []
        for el in sorted(ui_ir.get("elements", []), key=lambda e: e.get("z_order", 0)):
            bx = el["bbox"]
            r, g, b = _hex_to_rgb(el.get("solid_color_hex"), (200, 200, 200))
            is_btn = el.get("interaction", {}).get("is_interactive", False)
            eid = el["id"]
            text = (el.get("text") or "").replace('"', '\\"')
            if is_btn:
                comp_lines.append(
                    f'        // pf_id={eid}\n'
                    f'        JButton {eid} = new JButton("{text}");\n'
                    f'        {eid}.setBounds({bx["x"]}, {bx["y"]}, {bx["width"]}, {bx["height"]});\n'
                    f'        {eid}.setBackground(new Color({r}, {g}, {b}));\n'
                    f'        {eid}.setOpaque(true);\n'
                    f'        {eid}.setBorderPainted(false);\n'
                    f'        {eid}.setFocusPainted(false);\n'
                    f'        panel.add({eid});'
                )
            else:
                comp_lines.append(
                    f'        // pf_id={eid}\n'
                    f'        JPanel {eid} = new JPanel();\n'
                    f'        {eid}.setBounds({bx["x"]}, {bx["y"]}, {bx["width"]}, {bx["height"]});\n'
                    f'        {eid}.setBackground(new Color({r}, {g}, {b}));\n'
                    f'        panel.add({eid});'
                )

        java_src = f"""import javax.swing.*;
import java.awt.*;
import java.awt.image.BufferedImage;
import java.io.File;
import javax.imageio.ImageIO;

public class PixelForgeSwingApp {{
    public static void main(String[] args) throws Exception {{
        JPanel panel = new JPanel(null);
        panel.setPreferredSize(new Dimension({w}, {h}));
        panel.setSize({w}, {h});
        panel.setBackground(new Color({bg_r}, {bg_g}, {bg_b}));
{chr(10).join(comp_lines)}
        panel.doLayout();
        for (Component c : panel.getComponents()) {{ c.doLayout(); }}
        BufferedImage img = new BufferedImage({w}, {h}, BufferedImage.TYPE_INT_RGB);
        Graphics2D g2d = img.createGraphics();
        panel.paint(g2d);
        g2d.dispose();
        String outPath = args.length > 0 ? args[0] : "swing_render.png";
        ImageIO.write(img, "png", new File(outPath));
    }}
}}
"""
        java_path = out / "PixelForgeSwingApp.java"
        java_path.write_text(java_src, encoding="utf-8")
        return {"entry_file": str(java_path), "framework": self._framework}

    def build_and_capture(
        self,
        project_dir: str | Path,
        output_png: str | Path,
        width: int,
        height: int,
    ) -> dict[str, Any]:
        proj = Path(project_dir)
        java_file = proj / "PixelForgeSwingApp.java"
        subprocess.run(["javac", str(java_file)], check=True, capture_output=True, text=True)
        out_png = Path(output_png).resolve()
        out_png.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["java", "-Djava.awt.headless=true", "-cp", str(proj), "PixelForgeSwingApp", str(out_png)],
            check=True,
            capture_output=True,
            text=True,
        )
        with Image.open(out_png) as img:
            actual_w, actual_h = img.size
        return {
            "output_path": str(out_png),
            "actual": {"width": actual_w, "height": actual_h},
            "dimension_match": (actual_w == width and actual_h == height),
        }
