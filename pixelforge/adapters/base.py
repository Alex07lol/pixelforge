"""Base PlatformAdapter, CaptureAdapter, and Capability Registry for PixelForge V2."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class AdapterCapability:
    """Explicit capability & verification status declaration for an adapter."""

    adapter_id: str
    language: str
    framework: str
    detection: bool
    implementation: bool
    native_widgets: bool
    custom_rendering: bool
    screenshot_capture: bool
    source_mapping: bool
    auto_repair: bool
    status: str  # "Fully tested" | "Partially tested" | "Experimental" | "Planned" | "Unsupported"
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class CaptureAdapter(ABC):
    """Interface for capturing screenshots of a running application at exact target dimensions."""

    @abstractmethod
    def capture(self, target: str, output_path: str | Path, width: int, height: int) -> dict[str, Any]:
        """Capture application content at exact width x height without desktop chrome."""


class PlatformAdapter(ABC):
    """Interface for language/framework-specific UI reconstruction adapters."""

    @property
    @abstractmethod
    def capability(self) -> AdapterCapability:
        """Return declared capabilities and test status."""

    @abstractmethod
    def generate_from_ir(self, ui_ir: dict[str, Any], output_dir: str | Path) -> dict[str, Any]:
        """Generate native/framework UI code from UI-IR."""

    def build_and_capture(
        self,
        project_dir: str | Path,
        output_png: str | Path,
        width: int,
        height: int,
    ) -> dict[str, Any]:
        """Build/launch the target project and capture an exact-dimension screenshot."""
        raise NotImplementedError(f"{self.capability.adapter_id} does not support automated build_and_capture.")


class AdapterRegistry:
    """Central registry mapping adapter IDs to PlatformAdapter instances."""

    def __init__(self) -> None:
        self._adapters: dict[str, PlatformAdapter] = {}

    def register(self, adapter: PlatformAdapter) -> None:
        self._adapters[adapter.capability.adapter_id] = adapter

    def get(self, adapter_id: str) -> PlatformAdapter:
        if adapter_id not in self._adapters:
            raise KeyError(f"Unknown adapter '{adapter_id}'. Available: {sorted(self._adapters)}")
        return self._adapters[adapter_id]

    def list_capabilities(self) -> list[dict[str, Any]]:
        return [a.capability.to_dict() for a in self._adapters.values()]
