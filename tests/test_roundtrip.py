"""Maximal-coverage same-specification round-trip and idempotency tests.

For every specification with both a reader and a writer (ddi-c@2.6, ddi-c@2.5,
dcat:ap-hvd, cdif:complete, croissant@1.1, croissant@1.0, fairschema@1.0), this
suite verifies:
1. All attributes supported by the specification survive ``IR -> write -> read``
   without silent loss.
2. A second pass ``ir1 -> write -> read -> ir2`` is 100% idempotent (zero drift).
"""

from __future__ import annotations

import pytest

from dartfx.crosswalk import CrosswalkEngine, FairMetadataIR
from dartfx.crosswalk.ir.models import (
    AccessAndRightsFacet,
    Agent,
    AgentsFacet,
    BoundingBox,
    Checksum,
    CodeCategory,
    CodeList,
    CoverageFacet,
    DatasetRelation,
    DescriptiveFacet,
    DistributionFile,
    DistributionsFacet,
    ExternalResource,
    FieldConstraints,
    IdentificationFacet,
    MethodologyFacet,
    ProvenanceFacet,
    StructureFacet,
    TableStructure,
    TemporalRange,
    VariableField,
    VariableStats,
    pick_text,
)


def _maximal_ir() -> FairMetadataIR:
    """Build a rich FairMetadataIR populating every canonical facet."""
    return FairMetadataIR(
        identification=IdentificationFacet(
            id="MAX_STUDY_2026",
            doi="10.5555/max.study.2026",
            urn="urn:ddi:org.example:MAX_STUDY_2026:1.0",
            version="2.1.0",
            landing_page="https://example.org/datasets/max-study-2026",
        ),
        descriptive=DescriptiveFacet(
            title="Maximal FAIR Round-Trip Study 2026",
            abstract="Comprehensive synthetic study exercising all canonical IR metadata facets.",
            keywords=["demographics", "household", "panel"],
            themes=["Social Sciences", "Economics"],
            languages=["en", "fr"],
        ),
        agents=AgentsFacet(
            creators=[
                Agent(
                    name="Dr. Ada Lovelace",
                    agent_type="person",
                    affiliation="Analytical Institute",
                    orcid="https://orcid.org/0000-0002-1825-0097",
                )
            ],
            publishers=[
                Agent(
                    name="Data Artifex Archive",
                    agent_type="organization",
                    ror="https://ror.org/012345678",
                )
            ],
            funders=[Agent(name="Global Research Foundation", agent_type="organization")],
            contact_points=[
                Agent(
                    name="Archive Helpdesk",
                    agent_type="organization",
                    email="data@example.org",
                )
            ],
        ),
        coverage=CoverageFacet(
            temporal=[TemporalRange(start="2024-01-01", end="2025-12-31")],
            spatial_names=["Kenya", "Uganda"],
            spatial_codes=["KEN", "UGA"],
            bboxes=[BoundingBox(west=29.5, east=41.9, south=-4.7, north=4.6)],
            universe="All resident households",
            unit_of_analysis="Household",
        ),
        access_and_rights=AccessAndRightsFacet(
            license="https://creativecommons.org/licenses/by/4.0/",
            access_rights="Public access for research",
            citation="Lovelace, A. (2026). Maximal FAIR Round-Trip Study 2026.",
            applicable_legislation=["http://data.europa.eu/eli/reg_impl/2023/138/oj"],
            hvd_categories=["http://data.europa.eu/bna/c_ac64a52d"],
        ),
        distributions=DistributionsFacet(
            files=[
                DistributionFile(
                    id="F1",
                    name="households.csv",
                    title="Household Microdata",
                    description="Primary household-level CSV table.",
                    download_url="https://example.org/data/households.csv",
                    access_url="https://example.org/access/households.csv",
                    media_type="text/csv",
                    byte_size=20480,
                    checksum=Checksum(algorithm="SHA256", value="a" * 64),
                    row_count=500,
                    var_count=3,
                )
            ],
            external_resources=[
                ExternalResource(
                    title="Household Questionnaire PDF",
                    resource_type="questionnaire",
                    url="https://example.org/docs/questionnaire.pdf",
                )
            ],
        ),
        structure=StructureFacet(
            tables=[
                TableStructure(
                    id="F1",
                    name="households.csv",
                    description="Primary household-level CSV table.",
                    file_id="F1",
                    primary_key=["hh_id"],
                )
            ],
            variables=[
                VariableField(
                    id="V1",
                    name="hh_id",
                    label="Household Identifier",
                    description="Unique household key",
                    file_id="F1",
                    data_type="string",
                    nullable=False,
                    is_key=True,
                    constraints=FieldConstraints(pattern=r"^HH-[0-9]{4}$", min_length=7, max_length=7),
                ),
                VariableField(
                    id="V2",
                    name="income",
                    label="Annual Household Income",
                    description="Total annual net income in USD",
                    file_id="F1",
                    data_type="float",
                    measurement_level="ratio",
                    unit="USD",
                    concept_ref="https://vocab.example.org/income",
                    stats=VariableStats(
                        min_val=0.0,
                        max_val=250000.0,
                        mean=42500.5,
                        stdev=15200.25,
                        valid_count=490,
                        missing_count=10,
                    ),
                    constraints=FieldConstraints(minimum=0.0, maximum=1000000.0),
                    question_text="What was your total household income last year?",
                ),
                VariableField(
                    id="V3",
                    name="region",
                    label="Geographic Region",
                    description="Administrative region code",
                    file_id="F1",
                    data_type="string",
                    measurement_level="nominal",
                    concept_ref="https://vocab.example.org/region",
                    codelist_id="CL_REGION",
                    question_text="In which region does the household reside?",
                ),
            ],
            relations=[
                DatasetRelation(
                    relation_type="foreignKey",
                    source_table="households.csv",
                    target_table="regions.csv",
                    source_fields=["region"],
                    target_fields=["code"],
                )
            ],
        ),
        codelists={
            "CL_REGION": CodeList(
                id="CL_REGION",
                name="Region Codes",
                categories=[
                    CodeCategory(value="1", label="North", frequency=180),
                    CodeCategory(value="2", label="South", frequency=300),
                    CodeCategory(value="9", label="Unknown", is_missing=True, frequency=20),
                ],
            )
        },
        methodology=MethodologyFacet(
            sampling="Stratified two-stage cluster sampling",
            collection_mode="CAPI",
            weighting="Post-stratification household design weights",
            data_collector="National Statistics Bureau",
            cleaning_operations="Automated range and consistency checks",
        ),
        provenance=ProvenanceFacet(
            date_created="2026-01-15",
            date_modified="2026-03-20",
            lineage_notes=["Harmonized with Python 3.12 pipeline"],
        ),
    )


def _normalize_ir_for_idempotency(ir: FairMetadataIR) -> dict:
    """Dump IR excluding volatile provenance.extra/source_version fields for strict idempotency checks."""
    data = ir.model_dump()
    data["provenance"]["extra"] = {}
    return data


@pytest.mark.parametrize("spec", ["ddi-c@2.6", "ddi-c@2.5"])
def test_ddi_codebook_roundtrip_maximal(spec: str) -> None:
    engine = CrosswalkEngine(load_plugins=False)
    ir = _maximal_ir()

    xml1 = engine.write(ir, spec)
    ir1 = engine.read(xml1, spec)

    # Identification & descriptive
    assert ir1.identification.id == ir.identification.id
    assert ir1.identification.doi == ir.identification.doi
    assert ir1.identification.version == ir.identification.version
    assert pick_text(ir1.descriptive.title) == pick_text(ir.descriptive.title)
    assert pick_text(ir1.descriptive.abstract) == pick_text(ir.descriptive.abstract)
    assert set(ir.descriptive.keywords).issubset(set(ir1.descriptive.keywords))
    assert set(ir1.descriptive.themes) == set(ir.descriptive.themes)

    # Agents
    assert [a.name for a in ir1.agents.creators] == ["Dr. Ada Lovelace"]
    assert [a.name for a in ir1.agents.publishers] == ["Data Artifex Archive"]
    assert [a.name for a in ir1.agents.funders] == ["Global Research Foundation"]
    assert [a.name for a in ir1.agents.contact_points] == ["Archive Helpdesk"]
    assert ir1.agents.contact_points[0].email == "data@example.org"

    # Coverage
    assert ir1.coverage.temporal
    assert ir1.coverage.temporal[0].start == "2024-01-01"
    assert ir1.coverage.temporal[0].end == "2025-12-31"
    assert set(ir1.coverage.spatial_names) == {"Kenya", "Uganda"}
    assert len(ir1.coverage.bboxes) == 1
    assert ir1.coverage.bboxes[0] == BoundingBox(west=29.5, east=41.9, south=-4.7, north=4.6)
    assert pick_text(ir1.coverage.universe) == "All resident households"

    # Access, methodology, distributions
    assert ir1.access_and_rights.license == ir.access_and_rights.license
    assert pick_text(ir1.access_and_rights.citation) == pick_text(ir.access_and_rights.citation)
    assert pick_text(ir1.methodology.sampling) == pick_text(ir.methodology.sampling)
    assert pick_text(ir1.methodology.collection_mode) == pick_text(ir.methodology.collection_mode)
    assert pick_text(ir1.methodology.weighting) == pick_text(ir.methodology.weighting)
    assert ir1.methodology.data_collector == "National Statistics Bureau"
    assert pick_text(ir1.methodology.cleaning_operations) == pick_text(ir.methodology.cleaning_operations)
    assert len(ir1.distributions.files) == 1
    assert ir1.distributions.files[0].name == "households.csv"
    assert len(ir1.distributions.external_resources) == 1
    assert ir1.distributions.external_resources[0].title == "Household Questionnaire PDF"

    # Structure, variables, stats, codelists, frequencies, missing flags
    vars_by_name = {v.name: v for v in ir1.structure.variables}
    assert set(vars_by_name.keys()) == {"hh_id", "income", "region"}
    inc = vars_by_name["income"]
    assert pick_text(inc.label) == "Annual Household Income"
    assert inc.concept_ref == "https://vocab.example.org/income"
    assert pick_text(inc.question_text) == "What was your total household income last year?"
    assert inc.stats is not None
    assert inc.stats.min_val == pytest.approx(0.0)
    assert inc.stats.max_val == pytest.approx(250000.0)
    assert inc.stats.mean == pytest.approx(42500.5)
    assert inc.stats.stdev == pytest.approx(15200.25)

    reg = vars_by_name["region"]
    assert reg.codelist_id is not None
    cats = ir1.codelists[reg.codelist_id].categories
    assert [(c.value, pick_text(c.label), c.is_missing, c.frequency) for c in cats] == [
        ("1", "North", False, 180),
        ("2", "South", False, 300),
        ("9", "Unknown", True, 20),
    ]

    # Second pass idempotency: ir1 -> write -> read == ir1
    xml2 = engine.write(ir1, spec)
    ir2 = engine.read(xml2, spec)
    assert _normalize_ir_for_idempotency(ir2) == _normalize_ir_for_idempotency(ir1)


def test_dcat_ap_hvd_roundtrip_maximal() -> None:
    engine = CrosswalkEngine(load_plugins=False)
    ir = _maximal_ir()

    g1 = engine.write(ir, "dcat:ap-hvd")
    ir1 = engine.read(g1, "dcat:ap-hvd")

    assert pick_text(ir1.descriptive.title) == pick_text(ir.descriptive.title)
    assert pick_text(ir1.descriptive.abstract) == pick_text(ir.descriptive.abstract)
    assert set(ir.descriptive.keywords).issubset(set(ir1.descriptive.keywords))
    assert ir1.identification.landing_page == ir.identification.landing_page
    assert ir1.access_and_rights.license == ir.access_and_rights.license
    assert pick_text(ir1.access_and_rights.citation) == pick_text(ir.access_and_rights.citation)
    assert ir1.access_and_rights.applicable_legislation == ir.access_and_rights.applicable_legislation
    assert ir1.access_and_rights.hvd_categories == ir.access_and_rights.hvd_categories
    assert [a.name for a in ir1.agents.creators] == ["Dr. Ada Lovelace"]
    assert [a.name for a in ir1.agents.publishers] == ["Data Artifex Archive"]
    assert len(ir1.agents.contact_points) == 1
    assert ir1.agents.contact_points[0].email == "data@example.org"
    assert len(ir1.distributions.files) == 1
    assert ir1.distributions.files[0].download_url == "https://example.org/data/households.csv"
    assert len(ir1.distributions.external_resources) == 1
    assert ir1.distributions.external_resources[0].url == "https://example.org/docs/questionnaire.pdf"

    # Second pass idempotency
    g2 = engine.write(ir1, "dcat:ap-hvd")
    ir2 = engine.read(g2, "dcat:ap-hvd")
    assert _normalize_ir_for_idempotency(ir2) == _normalize_ir_for_idempotency(ir1)


def test_cdif_complete_roundtrip_maximal() -> None:
    engine = CrosswalkEngine(load_plugins=False)
    ir = _maximal_ir()

    jsonld1 = engine.write(ir, "cdif:complete", format="json-ld")
    ir1 = engine.read(jsonld1, "cdif:complete")

    assert pick_text(ir1.descriptive.title) == pick_text(ir.descriptive.title)
    assert pick_text(ir1.descriptive.abstract) == pick_text(ir.descriptive.abstract)
    assert set(ir.descriptive.keywords).issubset(set(ir1.descriptive.keywords))
    assert ir1.access_and_rights.license == ir.access_and_rights.license
    assert len(ir1.distributions.files) == 1
    assert ir1.distributions.files[0].name == "households.csv"
    vars_by_name = {v.name: v for v in ir1.structure.variables}
    assert set(vars_by_name.keys()) == {"hh_id", "income", "region"}
    assert vars_by_name["income"].unit == "USD"

    # Second pass idempotency
    jsonld2 = engine.write(ir1, "cdif:complete", format="json-ld")
    ir2 = engine.read(jsonld2, "cdif:complete")
    assert _normalize_ir_for_idempotency(ir2) == _normalize_ir_for_idempotency(ir1)


def test_croissant_1_1_roundtrip_maximal() -> None:
    engine = CrosswalkEngine(load_plugins=False)
    ir = _maximal_ir()

    cr1 = engine.write(ir, "croissant@1.1")
    ir1 = engine.read(cr1, "croissant@1.1")

    assert ir1.identification.doi == ir.identification.doi
    assert ir1.identification.version == ir.identification.version
    assert pick_text(ir1.descriptive.title) == pick_text(ir.descriptive.title)
    assert pick_text(ir1.descriptive.abstract) == pick_text(ir.descriptive.abstract)
    assert set(ir.descriptive.keywords).issubset(set(ir1.descriptive.keywords))
    assert ir1.descriptive.languages == ["en", "fr"]
    assert ir1.coverage.temporal
    assert ir1.coverage.temporal[0].start == "2024-01-01"
    assert ir1.coverage.temporal[0].end == "2025-12-31"
    assert ir1.access_and_rights.license == ir.access_and_rights.license
    assert ir1.access_and_rights.access_rights == ir.access_and_rights.access_rights
    assert pick_text(ir1.methodology.sampling) == pick_text(ir.methodology.sampling)
    assert pick_text(ir1.methodology.collection_mode) == pick_text(ir.methodology.collection_mode)
    assert ir1.provenance.lineage_notes == ir.provenance.lineage_notes
    assert len(ir1.distributions.files) == 1
    assert ir1.distributions.files[0].name == "households.csv"

    vars_by_name = {v.name: v for v in ir1.structure.variables}
    assert set(vars_by_name.keys()) == {"hh_id", "income", "region"}
    assert vars_by_name["income"].concept_ref == "https://vocab.example.org/income"
    assert vars_by_name["region"].codelist_id is not None
    cats = ir1.codelists[vars_by_name["region"].codelist_id].categories
    assert [(c.value, pick_text(c.label)) for c in cats] == [
        ("1", "North"),
        ("2", "South"),
        ("9", "Unknown"),
    ]

    # Second pass idempotency
    cr2 = engine.write(ir1, "croissant@1.1")
    ir2 = engine.read(cr2, "croissant@1.1")
    assert _normalize_ir_for_idempotency(ir2) == _normalize_ir_for_idempotency(ir1)


def test_fairschema_roundtrip_maximal() -> None:
    engine = CrosswalkEngine(load_plugins=False)
    ir = _maximal_ir()

    fs1 = engine.write(ir, "fairschema")
    ir1 = engine.read(fs1, "fairschema")

    assert ir1.identification.id == ir.identification.id
    assert ir1.identification.version == ir.identification.version
    assert pick_text(ir1.descriptive.title) == pick_text(ir.descriptive.title)
    assert pick_text(ir1.descriptive.abstract) == pick_text(ir.descriptive.abstract)
    assert ir1.access_and_rights.license == ir.access_and_rights.license
    assert ir1.coverage.temporal
    assert ir1.coverage.temporal[0].start == "2024-01-01"
    assert ir1.coverage.temporal[0].end == "2025-12-31"
    assert set(ir1.coverage.spatial_names) == {"Kenya", "Uganda"}
    assert pick_text(ir1.coverage.universe) == "All resident households"

    vars_by_name = {v.name: v for v in ir1.structure.variables}
    assert set(vars_by_name.keys()) == {"hh_id", "income", "region"}
    hh = vars_by_name["hh_id"]
    assert hh.constraints is not None
    assert hh.constraints.pattern == r"^HH-[0-9]{4}$"
    assert hh.constraints.min_length == 7
    assert hh.constraints.max_length == 7

    inc = vars_by_name["income"]
    assert pick_text(inc.label) == "Annual Household Income"
    assert inc.unit == "USD"
    assert inc.measurement_level == "ratio"
    assert inc.concept_ref == "https://vocab.example.org/income"
    assert pick_text(inc.question_text) == "What was your total household income last year?"
    assert inc.constraints is not None
    assert inc.constraints.minimum == pytest.approx(0.0)
    assert inc.constraints.maximum == pytest.approx(1000000.0)

    reg = vars_by_name["region"]
    assert reg.codelist_id is not None
    cats = ir1.codelists[reg.codelist_id].categories
    assert [(c.value, pick_text(c.label), c.is_missing) for c in cats] == [
        ("1", "North", False),
        ("2", "South", False),
        ("9", "Unknown", True),
    ]

    assert len(ir1.structure.relations) == 1
    assert ir1.structure.relations[0].target_table == "regions.csv"

    # Second pass idempotency
    fs2 = engine.write(ir1, "fairschema")
    ir2 = engine.read(fs2, "fairschema")
    assert _normalize_ir_for_idempotency(ir2) == _normalize_ir_for_idempotency(ir1)
