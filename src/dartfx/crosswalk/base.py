"""Abstract base classes for specification readers, writers, and direct bridges."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from dartfx.crosswalk.ir.models import FairMetadataIR
from dartfx.utils.validation import ValidationReport


class SpecReader(ABC):
    """Reads a concrete metadata artifact into a canonical ``FairMetadataIR``."""

    spec_id: str
    supported_versions: tuple[str, ...] = ()

    def detect_version(self, source: Any) -> str | None:
        """Detect the specification version of ``source`` if possible."""
        _ = source
        return self.supported_versions[0] if self.supported_versions else None

    def sniff(self, source: Any) -> Any:
        """Optional hook returning a ``SpecRef`` (or spec string) if this reader recognizes ``source``."""
        _ = source
        return None

    @abstractmethod
    def read(self, source: Any, **options: Any) -> FairMetadataIR:
        """Parse ``source`` into ``FairMetadataIR``."""


class SpecWriter(ABC):
    """Writes a canonical ``FairMetadataIR`` into a concrete target specification."""

    spec_id: str
    supported_versions: tuple[str, ...] = ()
    supported_profiles: tuple[str, ...] = ()

    @abstractmethod
    def write(
        self,
        ir: FairMetadataIR,
        version: str | None = None,
        profile: str | None = None,
        **options: Any,
    ) -> Any:
        """Serialize ``ir`` to the target specification representation."""


class DirectBridge(ABC):
    """Optional high-fidelity direct converter bypassing the IR."""

    source_spec: str
    target_spec: str

    @abstractmethod
    def convert(
        self,
        source: Any,
        version: str | None = None,
        profile: str | None = None,
        **options: Any,
    ) -> Any:
        """Directly convert ``source`` into the target representation."""


class SpecValidator(ABC):
    """Validates a metadata artifact against its specification and profile rules."""

    spec_id: str
    supported_profiles: tuple[str, ...] = ()

    @abstractmethod
    def validate(
        self,
        payload: Any,
        *,
        version: str | None = None,
        profile: str | None = None,
        strict: bool = False,
        include_profile: bool = True,
        include_shacl: bool = True,
        max_issues: int = 200,
    ) -> ValidationReport:
        """Validate ``payload`` and return a unified ``ValidationReport``."""
