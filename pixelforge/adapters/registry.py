"""Default Adapter Registry wiring all PixelForge V2.2 adapters."""

from __future__ import annotations

from adapters.base import AdapterRegistry
from adapters.cpp_native import CppNativeAdapter, PlannedPlatformAdapter
from adapters.java_native import JavaNativeAdapter
from adapters.minecraft import MinecraftLegacy189Adapter, MinecraftModernAdapter
from adapters.rust import RustAdapter
from adapters.web import WebAdapter


def create_default_registry() -> AdapterRegistry:
    """Instantiate and register all built-in PixelForge adapters without ID collisions."""
    reg = AdapterRegistry()
    reg.register(WebAdapter("html_css"))
    reg.register(WebAdapter("react"))
    reg.register(WebAdapter("vue"))
    reg.register(WebAdapter("svelte"))
    reg.register(RustAdapter("rust_custom"))
    reg.register(RustAdapter("rust_egui"))
    reg.register(RustAdapter("rust_iced"))
    reg.register(RustAdapter("rust_slint"))
    reg.register(RustAdapter("rust_gtk4"))
    reg.register(RustAdapter("rust_tauri"))
    reg.register(JavaNativeAdapter("java_swing"))
    reg.register(JavaNativeAdapter("javafx"))
    reg.register(JavaNativeAdapter("swt"))
    reg.register(MinecraftLegacy189Adapter())
    reg.register(MinecraftModernAdapter())
    reg.register(CppNativeAdapter("cpp_custom"))
    reg.register(CppNativeAdapter("dear_imgui"))
    reg.register(CppNativeAdapter("qt"))
    reg.register(CppNativeAdapter("sdl"))
    reg.register(PlannedPlatformAdapter("dotnet_wpf", "csharp", "wpf"))
    reg.register(PlannedPlatformAdapter("dotnet_avalonia", "csharp", "avalonia"))
    reg.register(PlannedPlatformAdapter("android_compose", "kotlin", "jetpack_compose"))
    reg.register(PlannedPlatformAdapter("apple_swiftui", "swift", "swiftui"))
    return reg
