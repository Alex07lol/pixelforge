"""Java Native Platform Adapters (Java Swing / JavaFX / SWT) for PixelForge V2.2."""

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


class JavaNativeAdapter(PlatformAdapter):
    """Generates Java Swing, JavaFX, or SWT applications from UI-IR."""

    def __init__(self, framework: str = "java_swing") -> None:
        self._framework = framework

    @property
    def capability(self) -> AdapterCapability:
        is_swing = self._framework == "java_swing"
        aid = "java_native" if is_swing else ("java_fx" if self._framework == "javafx" else "java_swt")
        cert = AdapterCertification(
            detection=True,
            ui_ir_compatibility=True,
            code_generation=True,
            compilation=is_swing,
            runtime_execution=is_swing,
            screenshot_capture=is_swing,
            visual_comparison=is_swing,
            defect_detection=is_swing,
            source_mapping=True,
            targeted_repair=is_swing,
            regression_recovery=is_swing,
        )
        return AdapterCapability(
            adapter_id=aid,
            language="java",
            framework=self._framework,
            detection=True,
            implementation=True,
            native_widgets=True,
            custom_rendering=True,
            build_support=True,
            runtime_support=is_swing,
            screenshot_capture=is_swing,
            source_mapping=True,
            auto_repair=is_swing,
            status="Fully tested" if is_swing else "Partially tested",
            primitive_support={
                "fill_rect": "native",
                "rounded_rect": "custom",
                "gradient_rect": "custom",
                "stroke_rect": "native",
                "draw_text": "native",
                "draw_image": "native",
                "transparency": "native",
            },
            certification=cert,
            notes="Java Swing compiles via javac and captures exact offscreen BufferedImage; JavaFX/SWT emit native code.",
        )

    def generate_from_ir(self, ui_ir: dict[str, Any], output_dir: str | Path) -> dict[str, Any]:
        self.negotiate_ui_ir(ui_ir)
        out = ensure_dir(output_dir)
        canvas = ui_ir["canvas"]
        w, h = int(canvas["width"]), int(canvas["height"])
        bg_r, bg_g, bg_b = _hex_to_rgb(canvas.get("background_hex"), (240, 240, 240))

        if self._framework == "javafx":
            return self._emit_javafx(ui_ir, out, w, h, canvas.get("background_hex", "#F0F0F0"))
        if self._framework == "swt":
            return self._emit_swt(ui_ir, out, w, h)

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
        return {"entry_file": str(java_path), "framework": "java_swing"}

    def _emit_javafx(self, ui_ir: dict[str, Any], out: Path, w: int, h: int, bg_hex: str) -> dict[str, Any]:
        nodes = []
        for el in sorted(ui_ir.get("elements", []), key=lambda e: e.get("z_order", 0)):
            bx = el["bbox"]
            eid = el["id"]
            col = el.get("solid_color_hex") or "#CCCCCC"
            rad = (el.get("corner_radii") or {}).get("top_left", 0)
            nodes.append(
                f'        // pf_id={eid}\n'
                f'        Rectangle {eid} = new Rectangle({bx["x"]}, {bx["y"]}, {bx["width"]}, {bx["height"]});\n'
                f'        {eid}.setArcWidth({rad * 2}); {eid}.setArcHeight({rad * 2});\n'
                f'        {eid}.setFill(Color.web("{col}"));\n'
                f'        root.getChildren().add({eid});'
            )
        src = f"""import javafx.application.Application;
import javafx.scene.Scene;
import javafx.scene.layout.Pane;
import javafx.scene.paint.Color;
import javafx.scene.shape.Rectangle;
import javafx.stage.Stage;

public class PixelForgeFxApp extends Application {{
    @Override
    public void start(Stage stage) {{
        Pane root = new Pane();
        root.setStyle("-fx-background-color: {bg_hex};");
{chr(10).join(nodes)}
        stage.setScene(new Scene(root, {w}, {h}));
        stage.show();
    }}
}}
"""
        entry = out / "PixelForgeFxApp.java"
        entry.write_text(src, encoding="utf-8")
        return {"entry_file": str(entry), "framework": "javafx"}

    def _emit_swt(self, ui_ir: dict[str, Any], out: Path, w: int, h: int) -> dict[str, Any]:
        rects = []
        for el in sorted(ui_ir.get("elements", []), key=lambda e: e.get("z_order", 0)):
            bx = el["bbox"]
            r, g, b = _hex_to_rgb(el.get("solid_color_hex"), (200, 200, 200))
            rects.append(
                f'        // pf_id={el["id"]}\n'
                f'        e.gc.setBackground(new Color(display, {r}, {g}, {b}));\n'
                f'        e.gc.fillRectangle({bx["x"]}, {bx["y"]}, {bx["width"]}, {bx["height"]});'
            )
        src = f"""import org.eclipse.swt.graphics.Color;
import org.eclipse.swt.widgets.*;

public class PixelForgeSwtApp {{
    public static void main(String[] args) {{
        Display display = new Display();
        Shell shell = new Shell(display);
        shell.setSize({w}, {h});
        shell.addPaintListener(e -> {{
{chr(10).join(rects)}
        }});
        shell.open();
        while (!shell.isDisposed()) {{ if (!display.readAndDispatch()) display.sleep(); }}
        display.dispose();
    }}
}}
"""
        entry = out / "PixelForgeSwtApp.java"
        entry.write_text(src, encoding="utf-8")
        return {"entry_file": str(entry), "framework": "swt"}

    def build_and_capture(
        self,
        project_dir: str | Path,
        output_png: str | Path,
        width: int,
        height: int,
    ) -> dict[str, Any]:
        if self._framework != "java_swing":
            raise NotImplementedError(f"{self._framework} requires external SDK runtime for capture.")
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
