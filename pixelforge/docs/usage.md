# PixelForge V2 Usage Guide

## Unified Pipeline CLI

```bash
# 1. Check dependencies
python -m pixelforge doctor

# 2. Analyze & decompose reference image (demo | production | improve)
python -m pixelforge analyze reference.png --out work --mode demo --config pixelforge/examples/pixelforge.config.json

# 3. Capture screenshot at exact reference dimensions (DPR=1)
python pixelforge/scripts/screenshot.py ./dist/index.html --out work/iter_01.png --width 640 --height 480

# 4. Run Two-Layer Comparison, recursive localization, component mapping & quality gate
python -m pixelforge verify reference.png work/iter_01.png --out work --project ./dist --config pixelforge/examples/pixelforge.config.json

# 5. Print consolidated report
python -m pixelforge report work
```

## Verification Loop

After implementing your UI and capturing a screenshot at the exact reference dimensions:

```bash
python scripts/screenshot.py ./dist/index.html --out work/iter_01.png --width 640 --height 480
python scripts/layer_comparator.py reference.png work/iter_01.png --out work/cmp_01 --regions work/regions.json
python scripts/difference_heatmap.py reference.png work/iter_01.png --out work/heatmap_01.png
python scripts/regression_tracker.py work/reconstruction.json --report work/cmp_01/comparison-report.json --screenshot work/iter_01.png --heatmap work/heatmap_01.png --change "Initial baseline"
```

## Running Tests

```bash
pytest tests/ -v
```
