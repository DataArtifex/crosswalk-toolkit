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

_MATCH_RANK: dict[MatchType, int] = {
    "unmapped": 0,
    "narrowMatch": 1,
    "broadMatch": 2,
    "closeMatch": 3,
    "exactMatch": 4,
}

_REQ_RANK: dict[RequirementLevel, int] = {
    "optional": 0,
    "recommended": 1,
    "required": 2,
}


def _parse_version_tuple(ver: str) -> tuple[int, ...]:
    parts: list[int] = []
    for seg in ver.strip().split("."):
        digits = "".join(ch for ch in seg if ch.isdigit())
        if digits:
            parts.append(int(digits))
    return tuple(parts)


class IrFacetDef(BaseModel):
    """Definition of a canonical IR facet path."""

    model_config = ConfigDict(extra="ignore")

    path: str
    label: str
    domain: str
    tier: Literal["core", "extended"] = "core"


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
        """Resolve this mapping rule for a given version and profile (supports composite profiles)."""
        resolved_ref = spec_ref.resolved()
        target_path = self.target_path
        match = self.match
        requirement = self.requirement
        loss_note = self.loss_note

        if resolved_ref.version:
            cur_v = _parse_version_tuple(resolved_ref.version)
            if self.since_version and cur_v < _parse_version_tuple(self.since_version):
                return ResolvedMapping(
                    ir_path=self.ir_path,
                    target_path=None,
                    match="unmapped",
                    requirement="optional",
                    loss_note=f"Only available since version {self.since_version}.",
                )
            if self.until_version and cur_v > _parse_version_tuple(self.until_version):
                return ResolvedMapping(
                    ir_path=self.ir_path,
                    target_path=None,
                    match="unmapped",
                    requirement="optional",
                    loss_note=f"Removed after version {self.until_version}.",
                )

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
            profile_names = [p.strip() for p in resolved_ref.profile.split(",") if p.strip()]
            if profile_names and any(p in self.profiles for p in profile_names):
                best_match: MatchType | None = None
                best_target: str | None = None
                best_note: str | None = loss_note
                strictest_req = requirement

                for prof in profile_names:
                    ov = self.profiles.get(prof)
                    if ov is None:
                        p_match, p_req, p_target, p_note = match, requirement, target_path, loss_note
                    else:
                        p_match = ov.match if ov.match is not None else match
                        p_req = ov.requirement if ov.requirement is not None else requirement
                        p_target = ov.target_path if ov.target_path is not None else target_path
                        p_note = (ov.loss_note or None) if ov.loss_note is not None else loss_note

                    if best_match is None or _MATCH_RANK[p_match] > _MATCH_RANK[best_match]:
                        best_match = p_match
                        best_target = p_target
                        best_note = p_note
                    if _REQ_RANK[p_req] > _REQ_RANK[strictest_req]:
                        strictest_req = p_req

                if best_match is not None:
                    match = best_match
                    target_path = best_target
                    loss_note = best_note
                requirement = strictest_req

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
