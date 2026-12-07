# PixelForge V2 Platform Support Matrix

PixelForge separates platform-independent **Visual Intelligence** (`ui-ir.json`) and **Visual Verification** (`layer_comparator.py` / `recursive_verifier.py`) from **Platform Adapters** (`adapters/`).

| Adapter ID | Language | Framework / Target | Detection | Codegen | Capture | Source Map | Auto Repair | Status |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `web_html` | HTML/CSS/JS | Static / Vanilla Web | Yes | Yes | Yes (Playwright) | Yes | Yes | **Fully tested** |
| `web_react` / `vue` / `svelte` | JS/TS | React / Vue / Svelte | Yes | Yes | Yes (Playwright) | Yes | Yes | **Partially tested** |
| `rust_custom` | Rust | Native `rustc` Renderer | Yes | Yes | Yes (PPM/PNG) | Yes | Yes | **Fully tested** |
| `rust_egui` / `iced` / `slint` / `tauri` | Rust | Native Rust GUI / Tauri | Yes | Yes | Limited | Yes | Limited | **Partially tested** |
| `java_native` | Java | Java Swing / Java2D | Yes | Yes | Yes (`BufferedImage`) | Yes | Yes | **Fully tested** |
| `minecraft_1_8_9_forge` | Java | Minecraft 1.8.9 Forge (`GuiScreen`) | Yes | Yes | No (needs MC client) | Yes | Limited | **Partially tested** |
| `minecraft_modern` | Java | Modern Forge / Fabric (`GuiGraphics`) | Yes | Yes | No (needs MC client) | Yes | Limited | **Experimental** |
| `cpp_native` | C++ | Dear ImGui / Qt / SDL / OpenGL | Yes | Yes | No | Yes | No | **Experimental** |
| `dotnet_wpf` / `avalonia` / `android_compose` / `apple_swiftui` | C# / Kotlin / Swift | Desktop / Mobile | No | No | No | No | No | **Planned** |

> Run `python -m pixelforge capabilities` to inspect live adapter registrations.
