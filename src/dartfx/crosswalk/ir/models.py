"""Canonical Metadata Intermediate Representation (IR) for cross-specification crosswalks."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

I18nText = str | dict[str, str]


def pick_text(value: I18nText | None, lang: str = "en") -> str | None:
    """Return a single string from an ``I18nText`` value, preferring ``lang``."""
    if value is None:
        return None
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned or None
    if lang in value and value[lang].strip():
        return value[lang].strip()
    for val in value.values():
        if val and val.strip():
            return val.strip()
    return None


def to_i18n_dict(value: I18nText | None, default_lang: str = "en") -> dict[str, str]:
    """Normalize an ``I18nText`` value into a ``{lang: text}`` dictionary."""
    if value is None:
        return {}
    if isinstance(value, str):
        cleaned = value.strip()
        return {default_lang: cleaned} if cleaned else {}
    return {k: v.strip() for k, v in value.items() if v and v.strip()}


class Identifier(BaseModel):
    """Normalized identifier (DOI, URN, Handle, etc.)."""

    model_config = ConfigDict(extra="ignore")

    value: str
    scheme: str | None = None
    is_doi: bool = False


class IdentificationFacet(BaseModel):
    """Dataset/study identification facet."""

    model_config = ConfigDict(extra="ignore")

    id: str
    doi: str | None = None
    urn: str | None = None
    identifiers: list[Identifier] = Field(default_factory=list)
    version: str | None = None
    landing_page: str | None = None


class DescriptiveFacet(BaseModel):
    """Descriptive discovery metadata facet."""

    model_config = ConfigDict(extra="ignore")

    title: I18nText | None = None
    alt_titles: list[I18nText] = Field(default_factory=list)
    abstract: I18nText | None = None
    keywords: list[str] = Field(default_factory=list)
    themes: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)


class Agent(BaseModel):
    """Person or organization with optional persistent identifiers."""

    model_config = ConfigDict(extra="ignore")

    name: str
    agent_type: Literal["person", "organization", "unknown"] = "unknown"
    role: str | None = None
    affiliation: str | None = None
    orcid: str | None = None
    ror: str | None = None
    email: str | None = None
    url: str | None = None


class AgentsFacet(BaseModel):
    """Authorship, publishing, funding, and contact agents."""

    model_config = ConfigDict(extra="ignore")

    creators: list[Agent] = Field(default_factory=list)
    publishers: list[Agent] = Field(default_factory=list)
    contributors: list[Agent] = Field(default_factory=list)
    funders: list[Agent] = Field(default_factory=list)
    contact_points: list[Agent] = Field(default_factory=list)


class TemporalRange(BaseModel):
    """Temporal coverage interval."""

    model_config = ConfigDict(extra="ignore")

    start: str | None = None
    end: str | None = None
    description: I18nText | None = None


class BoundingBox(BaseModel):
    """Geographic bounding box in WGS84 decimal degrees."""

    model_config = ConfigDict(extra="ignore")

    west: float
    east: float
    south: float
    north: float


class CoverageFacet(BaseModel):
    """Temporal, spatial, and analytical universe coverage."""

    model_config = ConfigDict(extra="ignore")

    temporal: list[TemporalRange] = Field(default_factory=list)
    spatial_names: list[str] = Field(default_factory=list)
    spatial_codes: list[str] = Field(default_factory=list)
    bboxes: list[BoundingBox] = Field(default_factory=list)
    universe: I18nText | None = None
    unit_of_analysis: I18nText | None = None


class AccessAndRightsFacet(BaseModel):
    """Licensing, access control, citation, and EU HVD compliance facet."""

    model_config = ConfigDict(extra="ignore")

    license: str | None = None
    license_name: str | None = None
    access_rights: str | None = None
    access_conditions: I18nText | None = None
    citation: I18nText | None = None
    applicable_legislation: list[str] = Field(default_factory=list)
    hvd_categories: list[str] = Field(default_factory=list)


class Checksum(BaseModel):
    """File/distribution checksum."""

    model_config = ConfigDict(extra="ignore")

    algorithm: str = "SHA256"
    value: str


class DistributionFile(BaseModel):
    """Downloadable or documented data distribution file."""

    model_config = ConfigDict(extra="ignore")

    id: str
    name: str
    title: I18nText | None = None
    description: I18nText | None = None
    download_url: str | None = None
    access_url: str | None = None
    media_type: str | None = None
    byte_size: int | None = None
    checksum: Checksum | None = None
    compress_format: str | None = None
    row_count: int | None = None
    var_count: int | None = None


class ExternalResource(BaseModel):
    """Supplementary documentation, questionnaire, report, or script."""

    model_config = ConfigDict(extra="ignore")

    title: str
    resource_type: str | None = None
    url: str | None = None
    media_type: str | None = None
    description: str | None = None


class DistributionsFacet(BaseModel):
    """Data distributions and external documentation resources."""

    model_config = ConfigDict(extra="ignore")

    files: list[DistributionFile] = Field(default_factory=list)
    external_resources: list[ExternalResource] = Field(default_factory=list)


class VariableStats(BaseModel):
    """Summary statistics for a variable/field."""

    model_config = ConfigDict(extra="ignore")

    min_val: float | int | None = None
    max_val: float | int | None = None
    mean: float | None = None
    stdev: float | None = None
    valid_count: int | None = None
    missing_count: int | None = None
    is_weighted: bool = False


class FieldConstraints(BaseModel):
    """JSON Schema / validation constraints on a variable/field."""

    model_config = ConfigDict(extra="ignore")

    pattern: str | None = None
    min_length: int | None = None
    max_length: int | None = None
    minimum: float | int | None = None
    maximum: float | int | None = None
    unique: bool | None = None
    enum: list[Any] | None = None


class CodeCategory(BaseModel):
    """A single value/label entry within a code list."""

    model_config = ConfigDict(extra="ignore")

    value: str
    label: I18nText | None = None
    is_missing: bool = False
    frequency: int | None = None
    weighted_frequency: float | None = None


class CodeList(BaseModel):
    """Reusable or variable-specific code list."""

    model_config = ConfigDict(extra="ignore")

    id: str
    name: str | None = None
    categories: list[CodeCategory] = Field(default_factory=list)


class DatasetRelation(BaseModel):
    """Foreign-key or structural relationship between tables/datasets."""

    model_config = ConfigDict(extra="ignore")

    relation_type: str = "foreignKey"
    source_table: str | None = None
    target_table: str
    source_fields: list[str] = Field(default_factory=list)
    target_fields: list[str] = Field(default_factory=list)
    cardinality: str | None = None
    description: I18nText | None = None


class VariableField(BaseModel):
    """Variable / column / field definition."""

    model_config = ConfigDict(extra="ignore")

    id: str
    name: str
    label: I18nText | None = None
    description: I18nText | None = None
    file_id: str | None = None
    data_type: Literal["integer", "number", "float", "string", "boolean", "date", "datetime", "object", "array"] = (
        "string"
    )
    format: str | None = None
    measurement_level: Literal["nominal", "ordinal", "interval", "ratio", "continuous", "discrete"] | None = None
    unit: str | None = None
    concept_ref: str | None = None
    concept_label: str | None = None
    is_array: bool = False
    nullable: bool = True
    is_key: bool = False
    is_weight: bool = False
    weight_variable_id: str | None = None
    universe: I18nText | None = None
    variable_group: str | None = None
    codelist_id: str | None = None
    stats: VariableStats | None = None
    constraints: FieldConstraints | None = None
    question_text: I18nText | None = None
    question_pre_text: I18nText | None = None
    question_post_text: I18nText | None = None
    interviewer_instructions: I18nText | None = None
    question_intent: I18nText | None = None


class TableStructure(BaseModel):
    """Logical table / recordSet grouping variables."""

    model_config = ConfigDict(extra="ignore")

    id: str
    name: str
    description: I18nText | None = None
    file_id: str | None = None
    primary_key: list[str] = Field(default_factory=list)


class StructureFacet(BaseModel):
    """Tabular/structural schema metadata."""

    model_config = ConfigDict(extra="ignore")

    tables: list[TableStructure] = Field(default_factory=list)
    variables: list[VariableField] = Field(default_factory=list)
    relations: list[DatasetRelation] = Field(default_factory=list)


class MethodologyFacet(BaseModel):
    """Survey and scientific data collection methodology."""

    model_config = ConfigDict(extra="ignore")

    sampling: I18nText | None = None
    collection_mode: I18nText | None = None
    weighting: I18nText | None = None
    data_collector: str | None = None
    cleaning_operations: I18nText | None = None


class ProvenanceFacet(BaseModel):
    """Lineage, dates, and source-specific extension metadata."""

    model_config = ConfigDict(extra="ignore")

    source_spec: str | None = None
    source_version: str | None = None
    date_created: str | None = None
    date_modified: str | None = None
    date_published: str | None = None
    software: list[str] = Field(default_factory=list)
    lineage_notes: list[str] = Field(default_factory=list)
    extra: dict[str, Any] = Field(default_factory=dict)


class FairMetadataIR(BaseModel):
    """Canonical Intermediate Representation (IR) spanning discovery, structure, provenance, and QA."""

    model_config = ConfigDict(extra="ignore")

    identification: IdentificationFacet
    descriptive: DescriptiveFacet = Field(default_factory=DescriptiveFacet)
    agents: AgentsFacet = Field(default_factory=AgentsFacet)
    coverage: CoverageFacet = Field(default_factory=CoverageFacet)
    access_and_rights: AccessAndRightsFacet = Field(default_factory=AccessAndRightsFacet)
    distributions: DistributionsFacet = Field(default_factory=DistributionsFacet)
    structure: StructureFacet = Field(default_factory=StructureFacet)
    codelists: dict[str, CodeList] = Field(default_factory=dict)
    methodology: MethodologyFacet = Field(default_factory=MethodologyFacet)
    provenance: ProvenanceFacet = Field(default_factory=ProvenanceFacet)

    def populated_paths(self) -> set[str]:
        """Return canonical IR dot-paths that are populated in this instance."""
        paths: set[str] = set()

        # Identification
        if self.identification.id:
            paths.add("identification.id")
        if self.identification.doi:
            paths.add("identification.doi")
        if self.identification.urn:
            paths.add("identification.urn")
        if self.identification.identifiers:
            paths.add("identification.identifiers")
        if self.identification.version:
            paths.add("identification.version")
        if self.identification.landing_page:
            paths.add("identification.landing_page")

        # Descriptive
        if self.descriptive.title:
            paths.add("descriptive.title")
        if self.descriptive.abstract:
            paths.add("descriptive.abstract")
        if self.descriptive.keywords:
            paths.add("descriptive.keywords")
        if self.descriptive.themes:
            paths.add("descriptive.themes")
        if self.descriptive.languages:
            paths.add("descriptive.languages")

        # Agents
        if self.agents.creators:
            paths.add("agents.creators")
            if any(a.orcid or a.ror for a in self.agents.creators):
                paths.add("agents.identifiers")
        if self.agents.publishers:
            paths.add("agents.publishers")
        if self.agents.funders:
            paths.add("agents.funders")
        if self.agents.contact_points:
            paths.add("agents.contact_points")

        # Coverage
        if self.coverage.temporal:
            paths.add("coverage.temporal")
        if self.coverage.spatial_names or self.coverage.spatial_codes:
            paths.add("coverage.spatial")
        if self.coverage.bboxes:
            paths.add("coverage.bboxes")
        if self.coverage.universe:
            paths.add("coverage.universe")

        # Access & Rights
        if self.access_and_rights.license:
            paths.add("access_and_rights.license")
        if self.access_and_rights.access_rights or self.access_and_rights.access_conditions:
            paths.add("access_and_rights.access_rights")
        if self.access_and_rights.citation:
            paths.add("access_and_rights.citation")
        if self.access_and_rights.applicable_legislation:
            paths.add("access_and_rights.applicable_legislation")
        if self.access_and_rights.hvd_categories:
            paths.add("access_and_rights.hvd_categories")

        # Distributions
        if self.distributions.files:
            paths.add("distributions.files")
            if any(f.checksum is not None for f in self.distributions.files):
                paths.add("distributions.checksums")
        if self.distributions.external_resources:
            paths.add("distributions.external_resources")

        # Structure, Codelists, Stats, Validation, Multilingual
        if self.structure.tables:
            paths.add("structure.tables")
        if self.structure.variables:
            paths.add("structure.variables")
            if any(v.name for v in self.structure.variables):
                paths.add("structure.variables.name")
            if any(v.label for v in self.structure.variables):
                paths.add("structure.variables.label")
            if any(v.description for v in self.structure.variables):
                paths.add("structure.variables.description")
            if any(v.data_type for v in self.structure.variables):
                paths.add("structure.variables.data_type")
            if any(v.concept_ref for v in self.structure.variables):
                paths.add("structure.variables.concept_ref")
            if any(v.unit for v in self.structure.variables):
                paths.add("structure.variables.unit")
            if any(v.measurement_level for v in self.structure.variables):
                paths.add("structure.variables.measurement_level")
            if any(v.is_weight or v.weight_variable_id for v in self.structure.variables):
                paths.add("structure.variables.weight_var")
            if any(v.universe for v in self.structure.variables):
                paths.add("structure.variables.universe")
            if any(v.variable_group for v in self.structure.variables):
                paths.add("structure.variable_groups")
            if any(v.question_text for v in self.structure.variables):
                paths.add("questions.literal")
            if any(
                v.question_pre_text or v.question_post_text or v.interviewer_instructions
                for v in self.structure.variables
            ):
                paths.add("questions.context")
            if any(v.question_intent for v in self.structure.variables):
                paths.add("questions.intent")
            if any(v.stats is not None for v in self.structure.variables):
                paths.add("statistics.summary")
                if any(v.stats is not None and v.stats.is_weighted for v in self.structure.variables):
                    paths.add("statistics.weighted")
            if any(v.constraints is not None and v.constraints.pattern for v in self.structure.variables):
                paths.add("validation_constraints.pattern")
            if any(
                v.constraints is not None and (v.constraints.minimum is not None or v.constraints.maximum is not None)
                for v in self.structure.variables
            ):
                paths.add("validation_constraints.bounds")
        if self.structure.relations:
            paths.add("structure.relations")

        if self.codelists:
            paths.add("codelists.categories")
            if any(cat.is_missing for cl in self.codelists.values() for cat in cl.categories):
                paths.add("codelists.missing_flags")
            if any(cat.frequency is not None for cl in self.codelists.values() for cat in cl.categories):
                paths.add("codelists.frequencies")
            if any(cat.weighted_frequency is not None for cl in self.codelists.values() for cat in cl.categories):
                paths.add("statistics.weighted")

        # Methodology
        if self.methodology.sampling:
            paths.add("methodology.sampling")
        if self.methodology.collection_mode:
            paths.add("methodology.collection_mode")
        if self.methodology.weighting:
            paths.add("methodology.weighting")

        # Provenance & i18n
        if self.provenance.date_created:
            paths.add("provenance.date_created")
        if self.provenance.date_modified:
            paths.add("provenance.date_modified")
        if self.provenance.lineage_notes or self.provenance.software:
            paths.add("provenance.lineage")

        if isinstance(self.descriptive.title, dict) and len(self.descriptive.title) > 1:
            paths.add("multilingual.i18n")
        elif any(isinstance(v.label, dict) and len(v.label) > 1 for v in self.structure.variables):
            paths.add("multilingual.i18n")

        return paths


def allocate_variables_per_file(
    variables: list[VariableField],
    max_variables: int | None = None,
) -> tuple[list[VariableField], dict[str, Any]]:
    """Allocate variables fairly across files using water-filling when ``max_variables`` is set."""
    total = len(variables)
    if max_variables is not None and max_variables <= 0:
        return [], {
            "total_variables": total,
            "included_variables": 0,
            "truncated": total > 0,
        }
    if max_variables is None or total <= max_variables:
        return variables, {
            "total_variables": total,
            "included_variables": total,
            "truncated": False,
        }

    by_file: dict[str, list[VariableField]] = {}
    for var in variables:
        key = var.file_id or "_default"
        by_file.setdefault(key, []).append(var)

    counts = {k: len(v) for k, v in by_file.items()}
    remaining = max_variables
    alloc: dict[str, int] = dict.fromkeys(counts, 0)
    active = list(counts.keys())

    while remaining > 0 and active:
        share = max(1, remaining // len(active))
        next_active: list[str] = []
        for k in active:
            if remaining <= 0:
                break
            cap = counts[k] - alloc[k]
            give = min(cap, share, remaining)
            alloc[k] += give
            remaining -= give
            if alloc[k] < counts[k]:
                next_active.append(k)
        active = next_active

    selected: list[VariableField] = []
    for k, group in by_file.items():
        selected.extend(group[: alloc[k]])

    return selected, {
        "total_variables": total,
        "included_variables": len(selected),
        "truncated": len(selected) < total,
        "per_file": {k: {"included": alloc[k], "total": counts[k]} for k in by_file},
    }
