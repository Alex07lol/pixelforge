# PixelForge V2.2 Installation & Multi-Harness Setup

## 1. Python Package Installation

```bash
pip install setuptools
pip install -e ./pixelforge --no-build-isolation
# Optional extras:
pip install rapidocr-onnxruntime playwright fonttools pytest
playwright install chromium
```

Verify installation from any directory:

```bash
python -m pixelforge doctor
```

## 2. Install as an AI Coding Skill (Any Harness)

PixelForge includes a built-in installer for **Antigravity**, **Claude Code**, **Codex**, **Cursor**, **Windsurf**, **Cline**, **FreeBuff**, **DeepSeek**, and generic `.agents/skills` harnesses:

```bash
# Install into all supported harnesses in the current workspace:
python -m pixelforge install-skill --harness all --target .

# Or target a specific harness / home directory:
python -m pixelforge install-skill --harness claude-code --target ~
python -m pixelforge install-skill --harness cursor --target .
python -m pixelforge install-skill --harness freebuff --target .
```
