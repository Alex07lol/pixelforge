"""Component-to-Code Mapping Engine for PixelForge V2."""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Any

from adapters.detector import detect_project
from common import load_json, save_json


def detect_framework(project_dir: str | Path) -> str:
    """Detect frontend or native UI framework from project directory."""
    return detect_project(project_dir).get("framework", "unknown")


def _scan_source_files(project_dir: str | Path) -> list[Path]:
    root = Path(project_dir)
    exts = {
        ".html", ".css", ".scss", ".tsx", ".jsx", ".ts", ".js", ".vue", ".svelte",
        ".rs", ".slint", ".java", ".fxml", ".cpp", ".cc", ".c", ".hpp", ".h",
    }
    files: list[Path] = []
    for fp in root.rglob("*"):
        if not fp.is_file():
            continue
        if any(part in ("node_modules", ".git", "dist", "build", "target", "work", "snapshots") for part in fp.parts):
            continue
        if fp.suffix.lower() in exts:
            files.append(fp)
    return sorted(files)


def build_component_map(
    elements_json_path: str | Path,
    project_dir: str | Path,
    output_path: str | Path | None = None,
) -> dict[str, Any]:
    """Map reference elements in elements.json to implementation files, selectors, and properties."""
    elements_doc = load_json(elements_json_path)
    proj = Path(project_dir)
    framework = detect_framework(proj)
    src_files = _scan_source_files(proj)

    file_texts: dict[str, str] = {}
    for fp in src_files:
        try:
            file_texts[str(fp)] = fp.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue

    mappings: list[dict[str, Any]] = []
    for elem in elements_doc.get("elements", []):
        eid = elem["id"]
        if eid == "root":
            continue
        typo_text = (elem.get("visual", {}).get("typography") or {}).get("text", "").strip()

        matched_file = None
        matched_selector = None
        confidence = "unmapped"

        # 1. Exact data-pf-id / pf_id=<eid> / element_id match across Web, Rust, Java, C++, Minecraft
        for fpath, content in file_texts.items():
            if f'pf_id={eid}' in content or f'data-pf-id="{eid}"' in content or f"data-pf-id='{eid}'" in content or eid in content:
                matched_file = fpath
                # Extract line number & nearest symbol for native code
                lines = content.splitlines()
                line_num = next((i + 1 for i, ln in enumerate(lines) if eid in ln), None)
                if fpath.endswith((".rs", ".java", ".cpp", ".c")):
                    matched_selector = f"{Path(fpath).name}:{line_num}" if line_num else Path(fpath).name
                else:
                    matched_selector = f'[data-pf-id="{eid}"]'
                confidence = "exact_id"
                break

        # 2. Text-content match in markup to locate enclosing tag/class/id
        if matched_file is None and typo_text and len(typo_text) >= 3:
            esc = re.escape(typo_text[:28])
            tag_pattern = re.compile(r'<([a-zA-Z0-9_-]+)([^>]*)>[^<]*' + esc, re.IGNORECASE)
            for fpath, content in file_texts.items():
                m = tag_pattern.search(content)
                if m:
                    matched_file = fpath
                    attrs = m.group(2)
                    cls_m = re.search(r'class(?:Name)?=["\']([^"\']+)["\']', attrs)
                    id_m = re.search(r'id=["\']([^"\']+)["\']', attrs)
                    if id_m:
                        matched_selector = f"#{id_m.group(1)}"
                    elif cls_m:
                        matched_selector = "." + cls_m.group(1).strip().split()[0]
                    else:
                        matched_selector = m.group(1)
                    confidence = "text_heuristic"
                    break

        mappings.append({
            "element_id": eid,
            "parent_id": elem.get("parent_id"),
            "bbox": elem.get("bbox"),
            "z_order": elem.get("z_order", 0),
            "component": matched_selector or f"Element_{eid}",
            "source_file": matched_file,
            "style_source": matched_file,
            "selector": matched_selector,
            "mapping_confidence": confidence,
            "properties": {
                "position": f"left:{elem['bbox']['x']}px; top:{elem['bbox']['y']}px",
                "size": f"width:{elem['bbox']['width']}px; height:{elem['bbox']['height']}px",
                "background": (elem.get("visual", {}).get("gradient") or {}).get("css")
                or elem.get("visual", {}).get("background_hex"),
                "font_family": ((elem.get("visual", {}).get("typography") or {}).get("best_candidate") or {}).get("font"),
            },
            "asset_path": elem.get("visual", {}).get("asset_path"),
            "status": "mapped" if matched_file else "uncertain",
        })

    doc = {
        "schema_version": "2.0.0",
        "framework": framework,
        "project_dir": str(proj.resolve()),
        "mappings": mappings,
    }
    if output_path:
        save_json(doc, output_path)
    return doc


def locate_repair_target(
    diagnostic: dict[str, Any],
    component_map: dict[str, Any],
) -> dict[str, Any]:
    """Produce a source-aware repair target from a diagnostic entry and component map."""
    reg_id = diagnostic.get("region_id")
    for m in component_map.get("mappings", []):
        if m["element_id"] == reg_id:
            if m["source_file"]:
                return {
                    "element_id": reg_id,
                    "resolved": True,
                    "source_file": m["source_file"],
                    "selector": m["selector"],
                    "primary_cause": diagnostic.get("primary_cause"),
                    "recommended_action": diagnostic.get("recommended_action"),
                }
            break
    return {
        "element_id": reg_id,
        "resolved": False,
        "source_file": None,
        "selector": None,
        "primary_cause": diagnostic.get("primary_cause"),
        "recommended_action": (
            f"Uncertain source mapping for '{reg_id}'. Inspect {diagnostic.get('bbox')} manually "
            f"({diagnostic.get('recommended_action')})."
        ),
    }


def build_repair_tasks(
    diagnostics_report: dict[str, Any],
    component_map: dict[str, Any],
    heatmap_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    """Build structured repair tasks connecting diagnostics, visual crops, and mapped source code."""
    tasks: list[dict[str, Any]] = []
    for idx, diag in enumerate(diagnostics_report.get("diagnostics", []), start=1):
        target = locate_repair_target(diag, component_map)
        faulty_props = [d.get("property") for d in diag.get("diagnosis", []) if d.get("status") == "mismatch"]
        crops = diag.get("crops") or {}
        tasks.append({
            "task_id": f"repair_{idx:04d}",
            "element_id": diag.get("region_id"),
            "bbox": diag.get("bbox"),
            "ref_crop": crops.get("ref_crop"),
            "rec_crop": crops.get("rec_crop"),
            "heatmap": crops.get("heatmap") or (str(heatmap_path) if heatmap_path else None),
            "primary_cause": diag.get("primary_cause"),
            "faulty_property": faulty_props[0] if faulty_props else diag.get("primary_cause"),
            "source_file": target.get("source_file"),
            "selector": target.get("selector"),
            "mapping_resolved": target.get("resolved", False),
            "recommended_change": target.get("recommended_action"),
            "verification_requirement": "Re-capture at exact canvas dimensions and verify MAE/SSIM improvement.",
        })
    return tasks


def main() -> None:
    parser = argparse.ArgumentParser(description="Map PixelForge elements to project source files.")
    parser.add_argument("elements_json", help="Path to elements.json")
    parser.add_argument("project_dir", help="Path to frontend project directory")
    parser.add_argument("--out", "-o", default="component-map.json", help="Output JSON path")
    args = parser.parse_args()
    doc = build_component_map(args.elements_json, args.project_dir, args.out)
    mapped = sum(1 for m in doc["mappings"] if m["status"] == "mapped")
    print(f"Mapped {mapped}/{len(doc['mappings'])} elements ({doc['framework']}) -> {args.out}")


if __name__ == "__main__":
    main()
