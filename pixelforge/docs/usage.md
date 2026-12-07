# PixelForge Usage Guide

## Quick CLI Pipeline

Run the analysis and decomposition pipeline on any reference UI image:

```bash
python scripts/image_analyzer.py reference.png --out work
python scripts/image_decomposer.py reference.png --out work --max-depth 3
python scripts/gradient_analyzer.py work/regions.json --out work/gradients.json
python scripts/typography_analyzer.py reference.png --out work/typography.json
python scripts/asset_extractor.py work/regions.json --out work --typography work/typography.json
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
