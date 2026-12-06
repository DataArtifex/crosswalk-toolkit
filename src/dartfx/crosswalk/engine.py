"""Core CrosswalkEngine orchestrating readers, writers, fast-paths, plugins, and assessment."""

from __future__ import annotations

from importlib import metadata
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from dartfx.crosswalk.assess import CompatibilityAssessor, CompatibilityMatrix, CrosswalkReport
from dartfx.crosswalk.base import DirectBridge, SpecReader, SpecWriter
from dartfx.crosswalk.bridges.ddi import (
    DdiCodebookToCdiBridge,
    DdiCodebookToLifecycleBridge,
    FairSchemaToDdiCdiBridge,
    FairSchemaToDdiLifecycleBridge,
)
from dartfx.crosswalk.ir.models import FairMetadataIR
from dartfx.crosswalk.readers import (
    CdifReader,
    CroissantReader,
    DcatReader,
    DdiCodebookReader,
    FairSchemaReader,
)
from dartfx.crosswalk.registry import MappingRegistry
from dartfx.crosswalk.spec import SpecRef
from dartfx.crosswalk.writers import (
    CdifWriter,
    CroissantWriter,
    DcatWriter,
    DdiCodebookWriter,
    FairSchemaWriter,
)


class CrosswalkResult(BaseModel):
    """Result returned by ``CrosswalkEngine.convert()``."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    output: Any
    ir: FairMetadataIR | None = None
    report: CrosswalkReport


class CrosswalkEngine:
    """Hub-and-spoke crosswalk orchestrator with direct fast-paths and compatibility assessment."""

    def __init__(self, load_plugins: bool = True) -> None:
        self.registry = MappingRegistry(load_plugins=load_plugins)
        self.assessor = CompatibilityAssessor(self.registry)
        self._readers: dict[str, SpecReader] = {}
        self._writers: dict[str, SpecWriter] = {}
        self._bridges: dict[tuple[str, str], DirectBridge] = {}
        self._register_builtins()
        if load_plugins:
            self._load_plugin_readers()

    def _register_builtins(self) -> None:
        for reader in (
            DdiCodebookReader(),
            FairSchemaReader(),
            CroissantReader(),
            DcatReader(),
            CdifReader(),
        ):
            self.register_reader(reader)

        for writer in (
            DcatWriter(),
            CdifWriter(),
            CroissantWriter(),
            FairSchemaWriter(),
            DdiCodebookWriter(),
        ):
            self.register_writer(writer)

        for bridge in (
            DdiCodebookToLifecycleBridge(),
            DdiCodebookToCdiBridge(),
            FairSchemaToDdiLifecycleBridge(),
            FairSchemaToDdiCdiBridge(),
        ):
            self.register_bridge(bridge)

    def _load_plugin_readers(self) -> None:
        try:
            eps = metadata.entry_points(group="dartfx.crosswalk.readers")
        except Exception:
            return
        for ep in eps:
            try:
                loaded = ep.load()
                reader = loaded() if callable(loaded) else loaded
                if isinstance(reader, SpecReader):
                    self.register_reader(reader)
            except Exception:
                continue

    def register_reader(self, reader: SpecReader) -> None:
        """Register a ``SpecReader`` for ``reader.spec_id``."""
        self._readers[reader.spec_id] = reader

    def register_writer(self, writer: SpecWriter) -> None:
        """Register a ``SpecWriter`` for ``writer.spec_id``."""
        self._writers[writer.spec_id] = writer

    def register_bridge(self, bridge: DirectBridge) -> None:
        """Register a direct fast-path bridge between ``source_spec`` and ``target_spec``."""
        self._bridges[(bridge.source_spec, bridge.target_spec)] = bridge

    def list_readers(self) -> list[str]:
        """Return registered reader specification IDs."""
        return sorted(self._readers.keys())

    def list_writers(self) -> list[str]:
        """Return registered writer specification IDs."""
        return sorted(self._writers.keys())

    def list_bridges(self) -> list[tuple[str, str]]:
        """Return registered direct fast-path ``(source_spec, target_spec)`` pairs."""
        return sorted(self._bridges.keys())

    def read(self, source: Any, source_spec: str | SpecRef, **options: Any) -> FairMetadataIR:
        """Read ``source`` into a canonical ``FairMetadataIR``."""
        src_ref = SpecRef.parse(source_spec)
        if src_ref.spec not in self._readers:
            raise ValueError(f"No reader registered for specification '{src_ref.spec}'.")
        reader = self._readers[src_ref.spec]
        ir = reader.read(source, **options)
        if src_ref.version:
            ir.provenance.source_version = src_ref.version
        return ir

    def write(self, ir: FairMetadataIR, target_spec: str | SpecRef, **options: Any) -> Any:
        """Write a ``FairMetadataIR`` into ``target_spec``."""
        tgt_ref = SpecRef.parse(target_spec).resolved()
        if tgt_ref.spec not in self._writers:
            raise ValueError(f"No writer registered for specification '{tgt_ref.spec}'.")
        writer = self._writers[tgt_ref.spec]
        return writer.write(ir, version=tgt_ref.version, profile=tgt_ref.profile, **options)

    def convert(
        self,
        source: Any,
        source_spec: str | SpecRef,
        target_spec: str | SpecRef,
        strategy: Literal["auto", "ir", "direct"] = "auto",
        **options: Any,
    ) -> CrosswalkResult:
        """Convert ``source`` from ``source_spec`` to ``target_spec`` with a compatibility report."""
        src_ref = SpecRef.parse(source_spec)
        tgt_ref = SpecRef.parse(target_spec).resolved()
        bridge_key = (src_ref.spec, tgt_ref.spec)

        ir: FairMetadataIR | None = None
        if src_ref.spec in self._readers:
            try:
                ir = self.read(source, src_ref)
            except Exception:
                if strategy == "ir":
                    raise

        if strategy in {"auto", "direct"} and bridge_key in self._bridges:
            output = self._bridges[bridge_key].convert(
                source,
                version=tgt_ref.version,
                profile=tgt_ref.profile,
                **options,
            )
            report = (
                self.assessor.assess_instance(ir, tgt_ref, strategy="direct")
                if ir is not None
                else self.assessor.assess_specs(src_ref, tgt_ref)
            )
            return CrosswalkResult(output=output, ir=ir, report=report)

        if strategy == "direct":
            raise ValueError(f"No direct fast-path bridge registered for '{src_ref.spec} -> {tgt_ref.spec}'.")

        if ir is None:
            ir = self.read(source, src_ref)
        output = self.write(ir, tgt_ref, **options)
        report = self.assessor.assess_instance(ir, tgt_ref, strategy="ir")
        return CrosswalkResult(output=output, ir=ir, report=report)

    def assess_compatibility(self, source_spec: str | SpecRef, target_spec: str | SpecRef) -> CrosswalkReport:
        """Return static spec-to-spec compatibility, loss, and profile-gap assessment."""
        return self.assessor.assess_specs(source_spec, target_spec)

    def assess_instance(
        self,
        source: Any,
        source_spec: str | SpecRef,
        target_spec: str | SpecRef,
    ) -> CrosswalkReport:
        """Read ``source`` and assess actual instance-level loss against ``target_spec``."""
        ir = self.read(source, source_spec)
        return self.assessor.assess_instance(ir, target_spec)

    def generate_matrix(self, specs: list[str | SpecRef] | None = None) -> CompatibilityMatrix:
        """Generate a pairwise compatibility matrix across ``specs`` (or all built-in specs)."""
        target_specs: list[SpecRef | str] = (
            list(specs) if specs else [SpecRef.parse(d.spec).resolved() for d in self.registry.list_specs()]
        )
        return self.assessor.build_matrix(target_specs)
