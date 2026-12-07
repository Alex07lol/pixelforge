"""Coordinate Mapping Engine for PixelForge recursive decomposition."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class BoundingBox:
    """Axis-aligned integer bounding box in pixel coordinates."""

    x: int
    y: int
    width: int
    height: int

    @property
    def x2(self) -> int:
        return self.x + self.width

    @property
    def y2(self) -> int:
        return self.y + self.height

    @property
    def area(self) -> int:
        return self.width * self.height

    def to_dict(self) -> dict[str, int]:
        return {"x": self.x, "y": self.y, "width": self.width, "height": self.height}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BoundingBox":
        return cls(
            x=int(data["x"]),
            y=int(data["y"]),
            width=int(data["width"]),
            height=int(data["height"]),
        )


def local_to_global(
    local_bbox: BoundingBox | dict[str, int],
    parent_global_bbox: BoundingBox | dict[str, int],
    scale: float = 1.0,
) -> BoundingBox:
    """Convert a local crop bounding box (optionally inspected at `scale`) into global image coordinates."""
    loc = local_bbox if isinstance(local_bbox, BoundingBox) else BoundingBox.from_dict(local_bbox)
    par = parent_global_bbox if isinstance(parent_global_bbox, BoundingBox) else BoundingBox.from_dict(parent_global_bbox)
    if scale <= 0:
        raise ValueError("scale must be positive")
    gx = par.x + int(round(loc.x / scale))
    gy = par.y + int(round(loc.y / scale))
    gw = max(1, int(round(loc.width / scale)))
    gh = max(1, int(round(loc.height / scale)))
    return BoundingBox(gx, gy, gw, gh)


def global_to_local(
    global_bbox: BoundingBox | dict[str, int],
    parent_global_bbox: BoundingBox | dict[str, int],
    scale: float = 1.0,
) -> BoundingBox:
    """Convert global image coordinates into local coordinates relative to a parent crop."""
    glob = global_bbox if isinstance(global_bbox, BoundingBox) else BoundingBox.from_dict(global_bbox)
    par = parent_global_bbox if isinstance(parent_global_bbox, BoundingBox) else BoundingBox.from_dict(parent_global_bbox)
    if scale <= 0:
        raise ValueError("scale must be positive")
    lx = int(round((glob.x - par.x) * scale))
    ly = int(round((glob.y - par.y) * scale))
    lw = max(1, int(round(glob.width * scale)))
    lh = max(1, int(round(glob.height * scale)))
    return BoundingBox(lx, ly, lw, lh)


def chain_local_to_global(
    local_bbox: BoundingBox | dict[str, int],
    parent_chain: list[tuple[BoundingBox | dict[str, int], float]],
) -> BoundingBox:
    """Compose a chain of (parent_bbox, inspection_scale) without cumulative rounding drift."""
    loc = local_bbox if isinstance(local_bbox, BoundingBox) else BoundingBox.from_dict(local_bbox)
    x = float(loc.x)
    y = float(loc.y)
    w = float(loc.width)
    h = float(loc.height)
    for parent_box, scale in reversed(parent_chain):
        if scale <= 0:
            raise ValueError("scale must be positive")
        par = parent_box if isinstance(parent_box, BoundingBox) else BoundingBox.from_dict(parent_box)
        x = par.x + (x / float(scale))
        y = par.y + (y / float(scale))
        w = w / float(scale)
        h = h / float(scale)
    return BoundingBox(
        x=max(0, int(round(x))),
        y=max(0, int(round(y))),
        width=max(1, int(round(w))),
        height=max(1, int(round(h))),
    )


def iou(box_a: BoundingBox | dict[str, int], box_b: BoundingBox | dict[str, int]) -> float:
    """Compute Intersection over Union between two bounding boxes."""
    a = box_a if isinstance(box_a, BoundingBox) else BoundingBox.from_dict(box_a)
    b = box_b if isinstance(box_b, BoundingBox) else BoundingBox.from_dict(box_b)
    ix1 = max(a.x, b.x)
    iy1 = max(a.y, b.y)
    ix2 = min(a.x2, b.x2)
    iy2 = min(a.y2, b.y2)
    if ix2 <= ix1 or iy2 <= iy1:
        return 0.0
    inter = (ix2 - ix1) * (iy2 - iy1)
    union = a.area + b.area - inter
    return inter / float(union) if union > 0 else 0.0


def contains(outer: BoundingBox | dict[str, int], inner: BoundingBox | dict[str, int], tolerance: int = 0) -> bool:
    """Return True if `outer` contains `inner` within `tolerance` pixels."""
    o = outer if isinstance(outer, BoundingBox) else BoundingBox.from_dict(outer)
    i = inner if isinstance(inner, BoundingBox) else BoundingBox.from_dict(inner)
    return (
        i.x >= o.x - tolerance
        and i.y >= o.y - tolerance
        and i.x2 <= o.x2 + tolerance
        and i.y2 <= o.y2 + tolerance
    )


def resolve_hierarchy_coordinates(root_node: dict[str, Any]) -> dict[str, Any]:
    """Walk a region tree and verify/recompute global bbox from parent global bbox + local_bbox."""
    def _walk(node: dict[str, Any], parent_global: BoundingBox | None) -> None:
        if parent_global is None:
            node_global = BoundingBox.from_dict(node["bbox"])
        else:
            scale = float(node.get("inspection_scale", 1.0))
            node_global = local_to_global(node["local_bbox"], parent_global, scale=scale)
            node["bbox"] = node_global.to_dict()
        for child in node.get("children", []):
            _walk(child, node_global)

    _walk(root_node, None)
    return root_node


def main() -> None:
    parser = argparse.ArgumentParser(description="Transform local crop coordinates to global image coordinates.")
    parser.add_argument("--local", required=True, help='JSON string e.g. \'{"x":10,"y":20,"width":50,"height":30}\'')
    parser.add_argument("--parent", required=True, help='JSON string of parent global bbox')
    parser.add_argument("--scale", type=float, default=1.0, help="Inspection scale factor")
    args = parser.parse_args()
    res = local_to_global(json.loads(args.local), json.loads(args.parent), scale=args.scale)
    print(json.dumps(res.to_dict(), indent=2))


if __name__ == "__main__":
    main()
