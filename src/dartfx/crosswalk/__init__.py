"""Public API for dartfx-crosswalk."""

from dartfx.crosswalk.__about__ import __version__
from dartfx.crosswalk.assess import (
    CompatibilityAssessor,
    CompatibilityMatrix,
    CrosswalkReport,
    FieldDiagnostic,
)
from dartfx.crosswalk.base import DirectBridge, SpecReader, SpecWriter
from dartfx.crosswalk.engine import CrosswalkEngine, CrosswalkResult
from dartfx.crosswalk.ir.models import FairMetadataIR
from dartfx.crosswalk.registry import MappingRegistry
from dartfx.crosswalk.report import (
    CrosswalkCoverageReport,
    DomainSummary,
    PropertyRow,
    PropertySpecCell,
    SpecCoverageSummary,
)
from dartfx.crosswalk.sniff import detect_spec
from dartfx.crosswalk.spec import SpecRef

__all__ = [
    "CompatibilityAssessor",
    "CompatibilityMatrix",
    "CrosswalkCoverageReport",
    "CrosswalkEngine",
    "CrosswalkReport",
    "CrosswalkResult",
    "DirectBridge",
    "DomainSummary",
    "FairMetadataIR",
    "FieldDiagnostic",
    "MappingRegistry",
    "PropertyRow",
    "PropertySpecCell",
    "SpecCoverageSummary",
    "SpecReader",
    "SpecRef",
    "SpecWriter",
    "__version__",
    "detect_spec",
]
