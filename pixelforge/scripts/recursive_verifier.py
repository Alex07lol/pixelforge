"""Recursive Mismatch Investigation Engine for PixelForge V2."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from common import delta_e_cie76, ensure_dir, load_json, load_rgb, save_json
from layer_comparator import compute_metrics
from mismatch_classifier import classify_region_mismatch
from mismatch_localizer import localize_mismatch_clusters
from region_cropper import crop_region_pair


def run_recursive_verification(
    reference_path: str | Path,
    reconstruction_path: str | Path,
    output_dir: str | Path,
    regions_json_path: str | Path | None = None,
    elements_json_path: str | Path | None = None,
    component_map_path: str | Path | None = None,
    max_depth: int = 3,
    min_region_size: int = 8,
    mismatch_delta_e_threshold: float = 2.5,
    max_diagnostics: int = 20,
) -> dict[str, Any]:
    """Run global comparison, localize mismatch clusters, and recursively diagnose faulty regions."""
    ref_rgb = load_rgb(reference_path)
    rec_rgb = load_rgb(reconstruction_path)
    out = ensure_dir(output_dir)

    if ref_rgb.shape != rec_rgb.shape:
        report = {
            "schema_version": "2.0.0",
            "dimension_match": False,
            "global_metrics": {},
            "clusters": [],
            "diagnostics": [],
            "error": f"Dimension mismatch: {ref_rgb.shape[:2]} vs {rec_rgb.shape[:2]}",
        }
        save_json(report, out / "diagnostics.json")
        return report

    global_metrics = compute_metrics(ref_rgb, rec_rgb)
    regions_doc = load_json(regions_json_path) if regions_json_path and Path(regions_json_path).exists() else {}
    elements_doc = load_json(elements_json_path) if elements_json_path and Path(elements_json_path).exists() else {}
    comp_doc = load_json(component_map_path) if component_map_path and Path(component_map_path).exists() else {}

    flat_regions = regions_doc.get("flat_regions", [])
    elem_by_id = {e["id"]: e for e in elements_doc.get("elements", [])}
    comp_by_id = {c["element_id"]: c for c in comp_doc.get("mappings", [])}

    clusters = localize_mismatch_clusters(
        ref_rgb,
        rec_rgb,
        regions=flat_regions,
        delta_e_threshold=max(mismatch_delta_e_threshold, 3.0),
    )

    de_map = delta_e_cie76(ref_rgb, rec_rgb)
    diagnostics: list[dict[str, Any]] = []
    visited_boxes: set[tuple[int, int, int, int]] = set()
    crops_root = ensure_dir(out / "diagnostic_crops")

    def _investigate_node(node: dict[str, Any], depth: int) -> None:
        if len(diagnostics) >= max_diagnostics or depth > max_depth:
            return
        bx = node["bbox"]
        x, y, w, h = int(bx["x"]), int(bx["y"]), int(bx["width"]), int(bx["height"])
        if w < min_region_size and h < min_region_size:
            return
        box_key = (x, y, w, h)
        if box_key in visited_boxes:
            return

        patch_de = float(de_map[y : y + h, x : x + w].mean())
        if patch_de < mismatch_delta_e_threshold and node["id"] != "root":
            return

        visited_boxes.add(box_key)
        children = node.get("children", [])
        faulty_children = []
        for ch in children:
            cbx = ch["bbox"]
            ch_de = float(de_map[cbx["y"] : cbx["y"] + cbx["height"], cbx["x"] : cbx["x"] + cbx["width"]].mean())
            if ch_de >= mismatch_delta_e_threshold:
                faulty_children.append(ch)

        if faulty_children and depth < max_depth:
            for ch in faulty_children:
                _investigate_node(ch, depth + 1)
            return

        if node["id"] == "root" and clusters:
            # Root itself has localized clusters; diagnose top clusters directly
            return

        diag = classify_region_mismatch(ref_rgb, rec_rgb, node["id"], bx, elem_by_id.get(node["id"]))
        diag["depth"] = depth
        diag["crops"] = crop_region_pair(ref_rgb, rec_rgb, bx, crops_root, node["id"])
        diag["component_mapping"] = comp_by_id.get(node["id"])
        diagnostics.append(diag)

    if "root" in regions_doc:
        _investigate_node(regions_doc["root"], 0)

    # Also diagnose unassigned or top clusters not yet covered
    for cl in clusters[:max_diagnostics]:
        if len(diagnostics) >= max_diagnostics:
            break
        bx = cl["bbox"]
        box_key = (bx["x"], bx["y"], bx["width"], bx["height"])
        if box_key in visited_boxes:
            continue
        reg_id = cl["mapped_region_id"] or cl["cluster_id"]
        if any(d["region_id"] == reg_id for d in diagnostics):
            continue
        visited_boxes.add(box_key)
        diag = classify_region_mismatch(ref_rgb, rec_rgb, reg_id, bx, elem_by_id.get(reg_id))
        diag["depth"] = 1
        diag["crops"] = crop_region_pair(ref_rgb, rec_rgb, bx, crops_root, cl["cluster_id"])
        diag["component_mapping"] = comp_by_id.get(reg_id)
        diagnostics.append(diag)

    report = {
        "schema_version": "2.0.0",
        "dimension_match": True,
        "global_metrics": global_metrics,
        "clusters": clusters,
        "diagnostics": diagnostics,
    }
    save_json(report, out / "diagnostics.json")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run recursive mismatch localization and diagnosis.")
    parser.add_argument("reference", help="Path to reference image")
    parser.add_argument("reconstruction", help="Path to reconstruction screenshot")
    parser.add_argument("--out", "-o", default="pixelforge_diag", help="Output directory")
    parser.add_argument("--regions", default=None, help="Optional regions.json")
    parser.add_argument("--elements", default=None, help="Optional elements.json")
    parser.add_argument("--components", default=None, help="Optional component-map.json")
    args = parser.parse_args()
    res = run_recursive_verification(
        args.reference,
        args.reconstruction,
        args.out,
        regions_json_path=args.regions,
        elements_json_path=args.elements,
        component_map_path=args.components,
    )
    print(f"Found {len(res['clusters'])} mismatch clusters, {len(res['diagnostics'])} diagnostics -> {args.out}")


if __name__ == "__main__":
    main()
