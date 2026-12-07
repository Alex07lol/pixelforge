"""Minecraft Client UI Adapter Family (1.8.9 Forge Legacy & Modern Forge/Fabric) for PixelForge V2."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from adapters.base import AdapterCapability, AdapterCertification, PlatformAdapter
from common import ensure_dir


def _hex_to_argb_int(hex_str: str | None, opacity: float = 1.0) -> str:
    a = max(0, min(255, int(round(opacity * 255))))
    if not hex_str or not hex_str.startswith("#") or len(hex_str) < 7:
        return f"0x{a:02X}CCCCCC"
    return f"0x{a:02X}{hex_str[1:7].upper()}"


class MinecraftLegacy189Adapter(PlatformAdapter):
    """Generates Minecraft 1.8.9 Forge GuiScreen implementations from UI-IR."""

    @property
    def capability(self) -> AdapterCapability:
        cert = AdapterCertification(
            detection=True,
            ui_ir_compatibility=True,
            code_generation=True,
            source_mapping=True,
        )
        return AdapterCapability(
            adapter_id="minecraft_1_8_9_forge",
            language="java",
            framework="minecraft_forge_1.8.9",
            detection=True,
            implementation=True,
            native_widgets=True,
            custom_rendering=True,
            build_support=False,
            runtime_support=False,
            screenshot_capture=False,
            source_mapping=True,
            auto_repair=False,
            status="Partially tested",
            certification=cert,
            notes="Generates 1.8.9 GuiScreen + ScaledResolution + Gui.drawRect + GuiButton; live client capture is out of scope.",
        )

    def generate_from_ir(self, ui_ir: dict[str, Any], output_dir: str | Path) -> dict[str, Any]:
        out = ensure_dir(output_dir)
        canvas = ui_ir["canvas"]
        ref_w, ref_h = int(canvas["width"]), int(canvas["height"])

        init_buttons = []
        draw_calls = []
        btn_id = 0
        for el in sorted(ui_ir.get("elements", []), key=lambda e: e.get("z_order", 0)):
            bx = el["bbox"]
            eid = el["id"]
            argb = _hex_to_argb_int(el.get("solid_color_hex"), float(el.get("opacity", 1.0)))
            is_btn = el.get("interaction", {}).get("is_interactive", False)
            label = (el.get("text") or eid).replace('"', '\\"')

            if is_btn:
                btn_id += 1
                init_buttons.append(
                    f'        // pf_id={eid}\n'
                    f'        this.buttonList.add(new GuiButton({btn_id}, sx({bx["x"]}), sy({bx["y"]}), sw({bx["width"]}), sh({bx["height"]}), "{label}"));'
                )
            else:
                draw_calls.append(
                    f'        // pf_id={eid}\n'
                    f'        drawRect(sx({bx["x"]}), sy({bx["y"]}), sx({bx["x"] + bx["width"]}), sy({bx["y"] + bx["height"]}), {argb});'
                )
                if el.get("text"):
                    t_col = _hex_to_argb_int((el.get("font") or {}).get("color_hex") or "#FFFFFF", 1.0)
                    draw_calls.append(
                        f'        this.fontRendererObj.drawStringWithShadow("{label}", sx({bx["x"]}), sy({bx["y"]}), {t_col});'
                    )

        src = f"""package com.pixelforge.mc189;

import net.minecraft.client.gui.GuiButton;
import net.minecraft.client.gui.GuiScreen;
import net.minecraft.client.gui.ScaledResolution;
import net.minecraft.client.renderer.GlStateManager;
import java.io.IOException;

public class GuiPixelForgeScreen extends GuiScreen {{
    private static final int REF_WIDTH = {ref_w};
    private static final int REF_HEIGHT = {ref_h};

    private int sx(int x) {{ return Math.round((x / (float) REF_WIDTH) * this.width); }}
    private int sy(int y) {{ return Math.round((y / (float) REF_HEIGHT) * this.height); }}
    private int sw(int w) {{ return Math.max(1, Math.round((w / (float) REF_WIDTH) * this.width)); }}
    private int sh(int h) {{ return Math.max(1, Math.round((h / (float) REF_HEIGHT) * this.height)); }}

    @Override
    public void initGui() {{
        this.buttonList.clear();
{chr(10).join(init_buttons)}
    }}

    @Override
    public void drawScreen(int mouseX, int mouseY, float partialTicks) {{
        ScaledResolution sr = new ScaledResolution(this.mc);
        GlStateManager.enableBlend();
        GlStateManager.tryBlendFuncSeparate(770, 771, 1, 0);
        drawDefaultBackground();
{chr(10).join(draw_calls)}
        super.drawScreen(mouseX, mouseY, partialTicks);
        GlStateManager.disableBlend();
    }}

    @Override
    protected void actionPerformed(GuiButton button) throws IOException {{
        super.actionPerformed(button);
    }}
}}
"""
        out_file = out / "GuiPixelForgeScreen.java"
        out_file.write_text(src, encoding="utf-8")
        return {"entry_file": str(out_file), "framework": "minecraft_forge_1.8.9"}


class MinecraftModernAdapter(PlatformAdapter):
    """Generates Modern Minecraft (1.20+ Forge/Fabric Screen + GuiGraphics) implementations from UI-IR."""

    @property
    def capability(self) -> AdapterCapability:
        cert = AdapterCertification(
            detection=True,
            ui_ir_compatibility=True,
            code_generation=True,
            source_mapping=True,
        )
        return AdapterCapability(
            adapter_id="minecraft_modern",
            language="java",
            framework="minecraft_modern",
            detection=True,
            implementation=True,
            native_widgets=True,
            custom_rendering=True,
            build_support=False,
            runtime_support=False,
            screenshot_capture=False,
            source_mapping=True,
            auto_repair=False,
            status="Experimental",
            certification=cert,
            notes="Generates modern Screen + GuiGraphics; live client capture is out of scope.",
        )

    def generate_from_ir(self, ui_ir: dict[str, Any], output_dir: str | Path) -> dict[str, Any]:
        out = ensure_dir(output_dir)
        draw_calls = []
        for el in sorted(ui_ir.get("elements", []), key=lambda e: e.get("z_order", 0)):
            bx = el["bbox"]
            argb = _hex_to_argb_int(el.get("solid_color_hex"), float(el.get("opacity", 1.0)))
            draw_calls.append(
                f'        // pf_id={el["id"]}\n'
                f'        guiGraphics.fill({bx["x"]}, {bx["y"]}, {bx["x"] + bx["width"]}, {bx["y"] + bx["height"]}, {argb});'
            )

        src = f"""package com.pixelforge.mcmodern;

import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.network.chat.Component;

public class PixelForgeModernScreen extends Screen {{
    public PixelForgeModernScreen() {{
        super(Component.literal("PixelForge UI"));
    }}

    @Override
    public void render(GuiGraphics guiGraphics, int mouseX, int mouseY, float partialTick) {{
        this.renderBackground(guiGraphics, mouseX, mouseY, partialTick);
{chr(10).join(draw_calls)}
        super.render(guiGraphics, mouseX, mouseY, partialTick);
    }}
}}
"""
        out_file = out / "PixelForgeModernScreen.java"
        out_file.write_text(src, encoding="utf-8")
        return {"entry_file": str(out_file), "framework": "minecraft_modern"}
