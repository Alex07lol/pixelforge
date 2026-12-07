"""Real Source Snapshot & Rollback Manager for PixelForge iterations."""

from __future__ import annotations

import hashlib
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from common import ensure_dir, load_json, save_json


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class RollbackManager:
    """Manages per-iteration source file snapshots and safe selective restoration."""

    def __init__(self, snapshot_root: str | Path) -> None:
        self.root = ensure_dir(snapshot_root)
        self.manifest_path = self.root / "snapshots.json"
        if self.manifest_path.exists():
            self.manifest = load_json(self.manifest_path)
        else:
            self.manifest = {"schema_version": "2.0.0", "checkpoints": []}
            save_json(self.manifest, self.manifest_path)

    def create_checkpoint(
        self,
        iteration: int,
        tracked_files: list[str | Path],
        note: str = "",
    ) -> dict[str, Any]:
        """Snapshot only the specified tracked files for an iteration."""
        ckpt_dir = ensure_dir(self.root / f"iter_{iteration:04d}")
        files_meta: list[dict[str, Any]] = []
        for idx, fp in enumerate(tracked_files):
            src = Path(fp).resolve()
            if not src.exists() or not src.is_file():
                continue
            backup_name = f"{idx:03d}_{src.name}"
            backup_path = ckpt_dir / backup_name
            shutil.copy2(src, backup_path)
            files_meta.append({
                "source_path": str(src),
                "backup_path": str(backup_path),
                "sha256": _sha256_file(src),
            })

        ckpt = {
            "iteration": int(iteration),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "note": note,
            "files": files_meta,
        }
        self.manifest["checkpoints"].append(ckpt)
        save_json(self.manifest, self.manifest_path)
        return ckpt

    def restore_checkpoint(
        self,
        iteration: int,
        only_files: list[str | Path] | None = None,
    ) -> dict[str, Any]:
        """Restore tracked files from the specified iteration checkpoint without touching unrelated files."""
        target = None
        for ckpt in self.manifest.get("checkpoints", []):
            if ckpt["iteration"] == int(iteration):
                target = ckpt
                break
        if target is None:
            raise ValueError(f"Checkpoint for iteration {iteration} not found")

        allowed = {str(Path(p).resolve()) for p in only_files} if only_files else None
        restored: list[str] = []
        skipped: list[str] = []

        for entry in target.get("files", []):
            src_path = Path(entry["source_path"])
            bak_path = Path(entry["backup_path"])
            if allowed is not None and str(src_path.resolve()) not in allowed:
                skipped.append(str(src_path))
                continue
            if not bak_path.exists():
                skipped.append(str(src_path))
                continue
            src_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(bak_path, src_path)
            restored.append(str(src_path))

        return {
            "restored_from_iteration": int(iteration),
            "restored_files": restored,
            "skipped_files": skipped,
        }

    def list_checkpoints(self) -> list[dict[str, Any]]:
        """Return all recorded checkpoints."""
        return list(self.manifest.get("checkpoints", []))
