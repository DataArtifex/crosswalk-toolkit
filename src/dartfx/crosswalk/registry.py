"""Declarative YAML/SSSOM mapping registry loader."""

from __future__ import annotations

from importlib import metadata
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from dartfx.crosswalk.spec import SpecRef

MatchType = Literal["exactMatch", "closeMatch", "broadMatch", "narrowMatch", "unmapped"]
RequirementLevel = Literal["required", "recommended", "optional"]

MAPPINGS_DIR = Path(__file__).parent / "mappings"


class IrFacetDef(BaseModel):
    """Definition of a canonical IR facet path."""

    model_config = ConfigDict(extra="ignore")

    path: str
    label: str
    domain: str


class MappingOverride(BaseModel):
    """Profile or version-specific override on a mapping rule."""

    model_config = ConfigDict(extra="ignore")

    target_path: str | None = None
    match: MatchType | None = None
    requirement: RequirementLevel | None = None
    loss_note: str | None = None


class ResolvedMapping(BaseModel):
    """Resolved mapping rule for a specific ``SpecRef`` (version + profile)."""

    model_config = ConfigDict(extra="ignore")

    ir_path: str
    target_path: str | None = None
    match: MatchType = "unmapped"
    requirement: RequirementLevel = "optional"
    loss_note: str | None = None


class MappingEntry(BaseModel):
    """Raw mapping entry from a spec YAML file."""

    model_config = ConfigDict(extra="ignore")

    ir_path: str
    target_path: str | None = None
    match: MatchType = "unmapped"
    requirement: RequirementLevel = "optional"
    loss_note: str | None = None
    since_version: str | None = None
    until_version: str | None = None
    version_overrides: dict[str, MappingOverride] = Field(default_factory=dict)
    profiles: dict[str, MappingOverride] = Field(default_factory=dict)

    def resolve(self, spec_ref: SpecRef) -> ResolvedMapping:
        """Resolve this mapping rule for a given version and profile."""
        resolved_ref = spec_ref.resolved()
        target_path = self.target_path
        match = self.match
        requirement = self.requirement
        loss_note = self.loss_note

        if resolved_ref.version and resolved_ref.version in self.version_overrides:
            ov = self.version_overrides[resolved_ref.version]
            if ov.target_path is not None:
                target_path = ov.target_path
            if ov.match is not None:
                match = ov.match
            if ov.requirement is not None:
                requirement = ov.requirement
            if ov.loss_note is not None:
                loss_note = ov.loss_note or None

        if resolved_ref.profile:
            for prof in [p.strip() for p in resolved_ref.profile.split(",") if p.strip()]:
                if prof in self.profiles:
                    ov = self.profiles[prof]
                    if ov.target_path is not None:
                        target_path = ov.target_path
                    if ov.match is not None:
                        match = ov.match
                    if ov.requirement is not None:
                        requirement = ov.requirement
                    if ov.loss_note is not None:
                        loss_note = ov.loss_note or None

        return ResolvedMapping(
            ir_path=self.ir_path,
            target_path=target_path,
            match=match,
            requirement=requirement,
            loss_note=loss_note,
        )


class SpecMappingDoc(BaseModel):
    """Parsed YAML mapping document for a single specification."""

    model_config = ConfigDict(extra="ignore")

    spec: str
    label: str
    versions: list[str] = Field(default_factory=list)
    default_version: str | None = None
    profiles: dict[str, str] = Field(default_factory=dict)
    mappings: list[MappingEntry] = Field(default_factory=list)


class MappingRegistry:
    """Loads built-in and plugin-provided declarative specification mappings."""

    def __init__(self, mappings_dir: Path | None = None, load_plugins: bool = True) -> None:
        self._dir = mappings_dir or MAPPINGS_DIR
        self._facets: list[IrFacetDef] = []
        self._specs: dict[str, SpecMappingDoc] = {}
        self._load_builtin()
        if load_plugins:
            self._load_plugin_mappings()

    def _load_builtin(self) -> None:
        facets_file = self._dir / "ir_facets.yaml"
        if facets_file.exists():
            raw_facets = yaml.safe_load(facets_file.read_text(encoding="utf-8")) or {}
            self._facets = [IrFacetDef(**item) for item in raw_facets.get("facets", [])]

        for path in sorted(self._dir.glob("*.yaml")):
            if path.name == "ir_facets.yaml":
                continue
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            if "spec" in data:
                doc = SpecMappingDoc(**data)
                self._specs[doc.spec] = doc

    def _load_plugin_mappings(self) -> None:
        try:
            eps = metadata.entry_points(group="dartfx.crosswalk.mappings")
        except Exception:
            return
        for ep in eps:
            try:
                loaded: Any = ep.load()
                raw = loaded() if callable(loaded) else loaded
                if isinstance(raw, (str, Path)):
                    data = yaml.safe_load(Path(raw).read_text(encoding="utf-8")) or {}
                    doc = SpecMappingDoc(**data)
                elif isinstance(raw, dict):
                    doc = SpecMappingDoc(**raw)
                elif isinstance(raw, SpecMappingDoc):
                    doc = raw
                else:
                    continue
                self._specs[doc.spec] = doc
            except Exception:
                continue

    @property
    def facets(self) -> list[IrFacetDef]:
        """Return the ordered list of canonical IR facets."""
        return list(self._facets)

    def list_specs(self) -> list[SpecMappingDoc]:
        """Return all registered specification mapping documents."""
        return list(self._specs.values())

    def get_spec_doc(self, spec: str) -> SpecMappingDoc:
        """Return the mapping document for ``spec``."""
        if spec not in self._specs:
            raise KeyError(f"Unknown specification '{spec}' in mapping registry.")
        return self._specs[spec]

    def resolve_mappings(self, spec_ref: SpecRef | str) -> dict[str, ResolvedMapping]:
        """Resolve all IR-path mappings for ``spec_ref``."""
        ref = SpecRef.parse(spec_ref).resolved()
        doc = self.get_spec_doc(ref.spec)
        return {entry.ir_path: entry.resolve(ref) for entry in doc.mappings}
