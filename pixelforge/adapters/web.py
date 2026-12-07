"""Web Platform Adapters (HTML/CSS, React TSX, Vue SFC, Svelte SFC) for PixelForge V2.2."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from adapters.base import AdapterCapability, AdapterCertification, PlatformAdapter
from common import ensure_dir
from screenshot import capture_screenshot

_WEB_PRIMITIVES = {
    "fill_rect": "native",
    "rounded_rect": "native",
    "gradient_rect": "native",
    "linear_gradient": "native",
    "radial_gradient": "native",
    "stroke_rect": "native",
    "draw_text": "native",
    "draw_image": "native",
    "shadow": "native",
    "transparency": "native",
}


class WebAdapter(PlatformAdapter):
    """Generates framework-native HTML/CSS, React TSX, Vue SFC, or Svelte SFC from UI-IR."""

    def __init__(self, framework: str = "html_css") -> None:
        if framework not in ("html_css", "react", "vue", "svelte"):
            raise ValueError(f"Unsupported web framework: {framework}")
        self._framework = framework

    @property
    def capability(self) -> AdapterCapability:
        is_html = self._framework == "html_css"
        cert = AdapterCertification(
            detection=True,
            ui_ir_compatibility=True,
            code_generation=True,
            compilation=True,
            runtime_execution=is_html,
            screenshot_capture=is_html,
            visual_comparison=is_html,
            defect_detection=is_html,
            source_mapping=True,
            targeted_repair=is_html,
            regression_recovery=is_html,
        )
        return AdapterCapability(
            adapter_id="web_html" if is_html else f"web_{self._framework}",
            language="html_css_js_ts",
            framework=self._framework,
            detection=True,
            implementation=True,
            native_widgets=True,
            custom_rendering=True,
            build_support=True,
            runtime_support=is_html,
            screenshot_capture=is_html,
            source_mapping=True,
            auto_repair=is_html,
            status="Fully tested" if is_html else "Partially tested",
            primitive_support=_WEB_PRIMITIVES,
            certification=cert,
            notes="HTML/CSS verified end-to-end with Playwright; React/Vue/Svelte emit real framework components.",
        )

    def _build_css(self, ui_ir: dict[str, Any]) -> str:
        canvas = ui_ir["canvas"]
        w, h = int(canvas["width"]), int(canvas["height"])
        bg = canvas.get("background_hex", "#FFFFFF")
        rules = [
            "* { box-sizing: border-box; margin: 0; padding: 0; }",
            f".pf-canvas {{ position: relative; width: {w}px; height: {h}px; background: {bg}; overflow: hidden; font-family: sans-serif; }}",
            ".pf-el { position: absolute; }",
        ]
        for el in sorted(ui_ir.get("elements", []), key=lambda e: e.get("z_order", 0)):
            bx = el["bbox"]
            fill = (el.get("gradient") or {}).get("css") or el.get("solid_color_hex") or "transparent"
            br = el.get("border")
            b_css = f"{br['thickness']}px solid {br['color_hex']}" if br else "none"
            rad = (el.get("corner_radii") or {}).get("top_left", 0)
            shadow = (el.get("shadow") or {}).get("css") or "none"
            op = el.get("opacity", 1.0)
            rules.append(
                f".pf-{el['id']} {{ left: {bx['x']}px; top: {bx['y']}px; width: {bx['width']}px; height: {bx['height']}px; "
                f"background: {fill}; border: {b_css}; border-radius: {rad}px; box-shadow: {shadow}; opacity: {op}; z-index: {el.get('z_order', 0)}; }}"
            )
        return "\n".join(rules)

    def generate_from_ir(self, ui_ir: dict[str, Any], output_dir: str | Path) -> dict[str, Any]:
        self.negotiate_ui_ir(ui_ir)
        out = ensure_dir(output_dir)
        css_text = self._build_css(ui_ir)
        elements = sorted(ui_ir.get("elements", []), key=lambda e: e.get("z_order", 0))

        if self._framework == "html_css":
            (out / "styles.css").write_text(css_text, encoding="utf-8")
            body = []
            for el in elements:
                is_btn = el.get("interaction", {}).get("is_interactive", False)
                tag = "button" if is_btn else "div"
                extra = " type='button' style='cursor:pointer'" if is_btn else ""
                text = (el.get("text") or "").replace("<", "&lt;").replace(">", "&gt;")
                body.append(f"    <{tag} class='pf-el pf-{el['id']}' data-pf-id='{el['id']}'{extra}>{text}</{tag}>")
            html = (
                "<!DOCTYPE html>\n<html lang='en'>\n<head><meta charset='UTF-8'>\n"
                "<title>PixelForge Web Reconstruction</title>\n"
                "<link rel='stylesheet' href='styles.css'>\n</head>\n<body>\n"
                "  <div class='pf-canvas'>\n" + "\n".join(body) + "\n  </div>\n</body>\n</html>\n"
            )
            entry = out / "index.html"
            entry.write_text(html, encoding="utf-8")
            return {"entry_file": str(entry), "style_file": str(out / "styles.css"), "framework": "html_css"}

        if self._framework == "react":
            src_dir = ensure_dir(out / "src")
            (src_dir / "PixelForgeView.css").write_text(css_text, encoding="utf-8")
            jsx_lines = []
            for el in elements:
                is_btn = el.get("interaction", {}).get("is_interactive", False)
                tag = "button" if is_btn else "div"
                extra = ' type="button" style={{ cursor: "pointer" }}' if is_btn else ""
                text = (el.get("text") or "").replace("{", "&#123;").replace("}", "&#125;")
                jsx_lines.append(f'      <{tag} className="pf-el pf-{el["id"]}" data-pf-id="{el["id"]}"{extra}>{text}</{tag}>')
            tsx = (
                'import React from "react";\nimport "./PixelForgeView.css";\n\n'
                "export const PixelForgeView: React.FC = () => {\n  return (\n"
                '    <div className="pf-canvas">\n' + "\n".join(jsx_lines) + "\n    </div>\n  );\n};\n"
            )
            entry = src_dir / "PixelForgeView.tsx"
            entry.write_text(tsx, encoding="utf-8")
            return {"entry_file": str(entry), "style_file": str(src_dir / "PixelForgeView.css"), "framework": "react"}

        if self._framework == "vue":
            src_dir = ensure_dir(out / "src")
            tpl = []
            for el in elements:
                is_btn = el.get("interaction", {}).get("is_interactive", False)
                tag = "button" if is_btn else "div"
                extra = ' type="button" style="cursor:pointer"' if is_btn else ""
                text = el.get("text") or ""
                tpl.append(f'    <{tag} class="pf-el pf-{el["id"]}" data-pf-id="{el["id"]}"{extra}>{text}</{tag}>')
            vue = (
                "<template>\n  <div class=\"pf-canvas\">\n" + "\n".join(tpl) + "\n  </div>\n</template>\n\n"
                "<script setup lang=\"ts\">\n// Generated by PixelForge V2.2\n</script>\n\n"
                "<style scoped>\n" + css_text + "\n</style>\n"
            )
            entry = src_dir / "PixelForgeView.vue"
            entry.write_text(vue, encoding="utf-8")
            return {"entry_file": str(entry), "framework": "vue"}

        # Svelte
        src_dir = ensure_dir(out / "src")
        tpl = []
        for el in elements:
            is_btn = el.get("interaction", {}).get("is_interactive", False)
            tag = "button" if is_btn else "div"
            extra = ' type="button" style="cursor:pointer"' if is_btn else ""
            text = el.get("text") or ""
            tpl.append(f'  <{tag} class="pf-el pf-{el["id"]}" data-pf-id="{el["id"]}"{extra}>{text}</{tag}>')
        svelte = (
            "<script lang=\"ts\">\n  // Generated by PixelForge V2.2\n</script>\n\n"
            '<div class="pf-canvas">\n' + "\n".join(tpl) + "\n</div>\n\n"
            "<style>\n" + css_text + "\n</style>\n"
        )
        entry = src_dir / "PixelForgeView.svelte"
        entry.write_text(svelte, encoding="utf-8")
        return {"entry_file": str(entry), "framework": "svelte"}

    def build_and_capture(
        self,
        project_dir: str | Path,
        output_png: str | Path,
        width: int,
        height: int,
    ) -> dict[str, Any]:
        entry = Path(project_dir) / "index.html"
        if not entry.exists():
            raise FileNotFoundError(f"Browser capture requires an index.html entry (not found in {project_dir}).")
        return capture_screenshot(str(entry), output_png, width, height, wait_ms=200)
