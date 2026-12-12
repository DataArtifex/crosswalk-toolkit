"""Core CrosswalkEngine orchestrating readers, writers, fast-paths, plugins, and assessment."""

from __future__ import annotations

from importlib import metadata
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from dartfx.crosswalk.assess import CompatibilityAssessor, CompatibilityMatrix, CrosswalkReport
from dartfx.crosswalk.base import DirectBridge, SpecReader, SpecValidator, SpecWriter
from dartfx.crosswalk.bridges.ddi import (
    DdiCodebookToCdiBridge,
    DdiCodebookToLifecycleBridge,
    DdiLifecycleVersionBridge,
    FairSchemaToDdiCdiBridge,
    FairSchemaToDdiLifecycleBridge,
)
from dartfx.crosswalk.ir.models import FairMetadataIR
from dartfx.crosswalk.readers import (
    CdifReader,
    CroissantReader,
    DcatReader,
    DdiCodebookReader,
    DdiLifecycleReader,
    FairSchemaReader,
)
from dartfx.crosswalk.registry import MappingRegistry
from dartfx.crosswalk.report import CrosswalkCoverageReport, build_coverage_report
from dartfx.crosswalk.sniff import detect_spec as _detect_spec
from dartfx.crosswalk.spec import SpecRef
from dartfx.crosswalk.validators import (
    CdifValidator,
    CroissantValidator,
    DcatValidator,
    DdiCdiValidator,
    DdiCodebookValidator,
    DdiLifecycleValidator,
    FairSchemaValidator,
)
from dartfx.crosswalk.writers import (
    CdifWriter,
    CroissantWriter,
    DcatWriter,
    DdiCdiWriter,
    DdiCodebookWriter,
    DdiLifecycleWriter,
    FairSchemaWriter,
)
from dartfx.utils.validation import ValidationReport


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
        self._validators: dict[str, SpecValidator] = {}
        self._register_builtins()
        if load_plugins:
            self._load_plugin_readers()

    def _register_builtins(self) -> None:
        for reader in (
            DdiCodebookReader(),
            DdiLifecycleReader(),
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
            DdiLifecycleWriter(),
            DdiCdiWriter(),
        ):
            self.register_writer(writer)

        for bridge in (
            DdiCodebookToLifecycleBridge(),
            DdiCodebookToCdiBridge(),
            DdiLifecycleVersionBridge(),
            FairSchemaToDdiLifecycleBridge(),
            FairSchemaToDdiCdiBridge(),
        ):
            self.register_bridge(bridge)

        for validator in (
            DcatValidator(),
            CdifValidator(),
            CroissantValidator(),
            DdiCodebookValidator(),
            DdiLifecycleValidator(),
            DdiCdiValidator(),
            FairSchemaValidator(),
        ):
            self.register_validator(validator)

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

    def register_validator(self, validator: SpecValidator) -> None:
        """Register a ``SpecValidator`` for ``validator.spec_id``."""
        self._validators[validator.spec_id] = validator

    def list_validators(self) -> list[str]:
        """Return registered validator specification IDs."""
        return sorted(self._validators.keys())

    def validate(
        self,
        payload: Any,
        spec: str | SpecRef | None = None,
        *,
        profile: str | None = None,
        strict: bool = False,
        include_profile: bool = True,
        include_shacl: bool = True,
        max_issues: int = 200,
    ) -> ValidationReport:
        """Validate ``payload`` against its specification and profile rules.

        Auto-detects ``spec`` via :meth:`detect_spec` when omitted. An explicit
        ``profile`` overrides any profile component present in ``spec``.
        """
        ref = self.detect_spec(payload) if spec is None else SpecRef.parse(spec).resolved()
        if ref.spec not in self._validators:
            raise ValueError(f"No validator registered for specification '{ref.spec}'.")
        validator = self._validators[ref.spec]
        effective_profile = profile if profile is not None else ref.profile
        return validator.validate(
            payload,
            version=ref.version,
            profile=effective_profile,
            strict=strict,
            include_profile=include_profile,
            include_shacl=include_shacl,
            max_issues=max_issues,
        )

    def list_readers(self) -> list[str]:
        """Return registered reader specification IDs."""
        return sorted(self._readers.keys())

    def list_writers(self) -> list[str]:
        """Return registered writer specification IDs."""
        return sorted(self._writers.keys())

    def list_bridges(self) -> list[tuple[str, str]]:
        """Return registered direct fast-path ``(source_spec, target_spec)`` pairs."""
        return sorted(self._bridges.keys())

    def detect_spec(self, source: Any) -> SpecRef:
        """Auto-detect the specification of ``source`` (checking plugin ``sniff()`` hooks first)."""
        for reader in self._readers.values():
            try:
                detected = reader.sniff(source)
            except Exception:
                detected = None
            if detected is not None:
                return SpecRef.parse(detected)
        return _detect_spec(source)

    def read(self, source: Any, source_spec: str | SpecRef | None = None, **options: Any) -> FairMetadataIR:
        """Read ``source`` into a canonical ``FairMetadataIR`` (auto-detecting spec if ``source_spec`` is omitted)."""
        src_ref = self.detect_spec(source) if source_spec is None else SpecRef.parse(source_spec)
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
        source_spec: str | SpecRef | None = None,
        target_spec: str | SpecRef | None = None,
        strategy: Literal["auto", "ir", "direct"] = "auto",
        **options: Any,
    ) -> CrosswalkResult:
        """Convert ``source`` from ``source_spec`` (or auto-detected spec) to ``target_spec``."""
        if target_spec is None:
            raise ValueError("target_spec is required.")
        src_ref = self.detect_spec(source) if source_spec is None else SpecRef.parse(source_spec)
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
            if src_ref.spec == "ddi-l" and tgt_ref.spec == "ddi-l" and (tgt_ref.version or "").startswith("3"):
                try:
                    from dartfx.ddi.ddilifecycle import validate_ddi33_compatibility
                    from dartfx.ddi.ddilifecycle.model_4_0_rc1 import CogsValue

                    if isinstance(source, CogsValue):
                        for issue in validate_ddi33_compatibility(source):
                            report.warnings.append(f"{issue.path}: {issue.message}")
                except Exception:
                    pass
            return CrosswalkResult(output=output, ir=ir, report=report)

        if strategy == "direct":
            raise ValueError(f"No direct fast-path bridge registered for '{src_ref.spec} -> {tgt_ref.spec}'.")

        if ir is None:
            ir = self.read(source, src_ref)
        output = self.write(ir, tgt_ref, **options)
        report = self.assessor.assess_instance(ir, tgt_ref, strategy="ir")
        return CrosswalkResult(output=output, ir=ir, report=report)

    def assess(self, source_spec: str | SpecRef, target_spec: str | SpecRef) -> CrosswalkReport:
        """Alias for :meth:`assess_compatibility`."""
        return self.assess_compatibility(source_spec, target_spec)

    def assess_compatibility(self, source_spec: str | SpecRef, target_spec: str | SpecRef) -> CrosswalkReport:
        """Return static spec-to-spec compatibility, loss, and profile-gap assessment."""
        return self.assessor.assess_specs(source_spec, target_spec)

    def assess_instance(
        self,
        source: Any,
        source_spec: str | SpecRef | None = None,
        target_spec: str | SpecRef | None = None,
    ) -> CrosswalkReport:
        """Read ``source`` (auto-detecting if ``source_spec`` is omitted) and assess loss against ``target_spec``."""
        if target_spec is None:
            raise ValueError("target_spec is required.")
        ir = self.read(source, source_spec)
        return self.assessor.assess_instance(ir, target_spec)

    def _default_ref_for_doc(self, doc: Any) -> SpecRef:
        base = SpecRef.parse(doc.spec).resolved()
        version = base.version or doc.default_version or (doc.versions[0] if doc.versions else None)
        return SpecRef(spec=base.spec, version=version, profile=base.profile)

    def _resolve_spec_list(
        self,
        specs: list[str | SpecRef] | None = None,
        *,
        include_all_versions: bool = False,
        include_all_profiles: bool = False,
    ) -> list[SpecRef | str]:
        if specs:
            return list(specs)
        if include_all_versions or include_all_profiles:
            target_specs: list[SpecRef | str] = []
            seen: set[str] = set()

            def _add(ref: SpecRef) -> None:
                key = str(ref)
                if key not in seen:
                    seen.add(key)
                    target_specs.append(ref)

            for d in self.registry.list_specs():
                default_ref = self._default_ref_for_doc(d)
                _add(default_ref)
                if include_all_versions and d.versions:
                    for ver in d.versions:
                        _add(
                            SpecRef(
                                spec=d.spec,
                                version=ver,
                                profile=default_ref.profile if ver == default_ref.version else None,
                            )
                        )
                if include_all_profiles and d.profiles:
                    for prof in d.profiles:
                        _add(SpecRef(spec=d.spec, version=default_ref.version, profile=prof))
            return target_specs
        return [self._default_ref_for_doc(d) for d in self.registry.list_specs()]

    def generate_matrix(
        self,
        specs: list[str | SpecRef] | None = None,
        *,
        include_all_versions: bool = False,
    ) -> CompatibilityMatrix:
        """Generate a pairwise compatibility matrix across ``specs`` (or all registered specs)."""
        target_specs = self._resolve_spec_list(specs, include_all_versions=include_all_versions)
        return self.assessor.build_matrix(target_specs)

    def generate_report(
        self,
        specs: list[str | SpecRef] | None = None,
        *,
        include_all_versions: bool = False,
        include_all_profiles: bool = False,
        domains: list[str] | None = None,
        tier: Literal["all", "core", "extended"] = "all",
    ) -> CrosswalkCoverageReport:
        """Generate an in-depth property-by-standard crosswalk coverage report."""
        target_specs = self._resolve_spec_list(
            specs,
            include_all_versions=include_all_versions,
            include_all_profiles=include_all_profiles,
        )
        default_spec_labels: list[str] | None = None
        if specs is None and (include_all_versions or include_all_profiles):
            default_spec_labels = [str(self._default_ref_for_doc(d)) for d in self.registry.list_specs()]
        return build_coverage_report(
            self.assessor,
            target_specs,
            default_specs=default_spec_labels,
            domains=domains,
            tier=tier,
        )
