"""Base PlatformAdapter, CaptureAdapter, Certification, and Registry for PixelForge V2.2."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from ui_ir import negotiate_capabilities, validate_ui_ir


@dataclass(frozen=True)
class AdapterCertification:
    """11-stage formal adapter certification record."""

    detection: bool = False
    ui_ir_compatibility: bool = False
    code_generation: bool = False
    compilation: bool = False
    runtime_execution: bool = False
    screenshot_capture: bool = False
    visual_comparison: bool = False
    defect_detection: bool = False
    source_mapping: bool = False
    targeted_repair: bool = False
    regression_recovery: bool = False

    def summary(self) -> dict[str, Any]:
        stages = asdict(self)
        passed = sum(1 for v in stages.values() if v)
        return {
            "passed_stages": passed,
            "total_stages": len(stages),
            "implemented": self.code_generation,
            "built": self.compilation,
            "executed": self.runtime_execution,
            "captured": self.screenshot_capture,
            "visually_verified": self.visual_comparison and self.defect_detection,
            "automatically_repairable": self.source_mapping and self.targeted_repair,
            "stages": stages,
        }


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
    build_support: bool
    runtime_support: bool
    screenshot_capture: bool
    source_mapping: bool
    auto_repair: bool
    status: str  # "Fully tested" | "Partially tested" | "Experimental" | "Planned" | "Unsupported"
    supported_os: list[str] = field(default_factory=lambda: ["windows", "linux", "macos"])
    primitive_support: dict[str, str] = field(default_factory=dict)
    certification: AdapterCertification = field(default_factory=AdapterCertification)
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["certification"] = self.certification.summary()
        return d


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
        """Return declared capabilities and certification status."""

    def negotiate_ui_ir(self, ui_ir: dict[str, Any]) -> dict[str, Any]:
        """Validate UI-IR and check adapter primitive support before code generation."""
        validate_ui_ir(ui_ir)
        return negotiate_capabilities(ui_ir, self.capability.primitive_support)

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
        aid = adapter.capability.adapter_id
        if aid in self._adapters:
            raise ValueError(f"Duplicate adapter_id registration: '{aid}'")
        self._adapters[aid] = adapter

    def get(self, adapter_id: str) -> PlatformAdapter:
        if adapter_id not in self._adapters:
            raise KeyError(f"Unknown adapter '{adapter_id}'. Available: {sorted(self._adapters)}")
        return self._adapters[adapter_id]

    def list_capabilities(self) -> list[dict[str, Any]]:
        return [a.capability.to_dict() for a in self._adapters.values()]
