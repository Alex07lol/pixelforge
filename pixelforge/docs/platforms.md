# PixelForge V2.2 Platform Support & Certification Matrix

PixelForge separates platform-independent **Visual Intelligence** (`ui-ir.json` v2.2) and **Visual Verification** (`layer_comparator.py`, `recursive_verifier.py`) from **Platform Adapters** (`adapters/`).

| Adapter ID | Language | Framework / Target | Implemented | Built | Executed | Captured | Visually Verified | Auto-Repair | Status |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `web_html` | HTML/CSS/JS | Vanilla Web | Yes | Yes | Yes | Yes (Playwright) | Yes | Yes | **Fully tested** |
| `web_react` / `web_vue` / `web_svelte` | TS/JS | React TSX / Vue SFC / Svelte SFC | Yes | Yes | No | No (needs app build) | No | Partial | **Partially tested** |
| `rust_custom` | Rust | Native `rustc` Renderer | Yes | Yes | Yes | Yes (PPM/PNG) | Yes | Yes | **Fully tested** |
| `rust_egui` / `iced` / `slint` / `gtk4` / `tauri` | Rust | Native Rust GUI / Tauri | Yes | No | No | No | No | Partial | **Partially tested** |
| `java_native` | Java | Java Swing / Java2D | Yes | Yes | Yes | Yes (`BufferedImage`) | Yes | Yes | **Fully tested** |
| `java_fx` / `java_swt` | Java | JavaFX / Eclipse SWT | Yes | No | No | No | No | Partial | **Partially tested** |
| `cpp_custom` | C++17 | Native `g++` Renderer | Yes | Yes | Yes | Yes (PPM/PNG) | Yes | Yes | **Fully tested** |
| `cpp_imgui` / `cpp_qt` / `cpp_sdl` | C++ | Dear ImGui / Qt Widgets / SDL2 | Yes | No | No | No | No | Partial | **Partially tested** |
| `minecraft_1_8_9_forge` | Java | Minecraft 1.8.9 Forge (`GuiScreen`) | Yes | No | No | **Out of scope** | No | No | **Partially tested** |
| `minecraft_modern` | Java | Modern Forge / Fabric (`GuiGraphics`) | Yes | No | No | **Out of scope** | No | No | **Experimental** |
| `dotnet_wpf` / `avalonia` / `android_compose` / `apple_swiftui` | C# / Kotlin / Swift | Desktop / Mobile | No | No | No | No | No | No | **Planned** |

> Run `python -m pixelforge capabilities` to inspect live 11-stage certification data for every adapter.
