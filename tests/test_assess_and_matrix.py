"""Tests for declarative mapping registry, compatibility assessment, and matrix exports."""

from __future__ import annotations

from dartfx.crosswalk import CompatibilityAssessor, FairMetadataIR, MappingRegistry, SpecRef
from dartfx.crosswalk.ir.models import (
    DescriptiveFacet,
    IdentificationFacet,
    StructureFacet,
    VariableField,
)


def test_croissant_1_0_vs_1_1_fidelity_delta() -> None:
    assessor = CompatibilityAssessor(MappingRegistry(load_plugins=False))
    ir = FairMetadataIR(
        identification=IdentificationFacet(id="S1", landing_page="https://example.org/s1"),
        descriptive=DescriptiveFacet(title={"en": "Study", "fr": "Étude"}),
        structure=StructureFacet(
            variables=[
                VariableField(
                    id="V1",
                    name="age",
                    concept_ref="https://vocab.example.org/age",
                )
            ]
        ),
    )

    rep_10 = assessor.assess_instance(ir, "croissant@1.0")
    rep_11 = assessor.assess_instance(ir, "croissant@1.1")

    lost_10 = {d.ir_path for d in rep_10.lost}
    lost_11 = {d.ir_path for d in rep_11.lost}

    assert "structure.variables.concept_ref" in lost_10
    assert "multilingual.i18n" in lost_10
    assert "structure.variables.concept_ref" not in lost_11
    assert "multilingual.i18n" not in lost_11
    assert rep_11.fidelity_score > rep_10.fidelity_score


def test_dcat_ap_hvd_missing_required_detection() -> None:
    assessor = CompatibilityAssessor(MappingRegistry(load_plugins=False))
    ir = FairMetadataIR(
        identification=IdentificationFacet(id="S1"),
        descriptive=DescriptiveFacet(title="Survey 2025", abstract="Test abstract"),
    )
    rep = assessor.assess_instance(ir, "dcat:ap-hvd")
    missing_req = {d.ir_path for d in rep.missing_required}
    assert "access_and_rights.applicable_legislation" in missing_req
    assert "access_and_rights.hvd_categories" in missing_req
    assert "access_and_rights.license" in missing_req


def test_matrix_and_sssom_exports() -> None:
    assessor = CompatibilityAssessor(MappingRegistry(load_plugins=False))
    specs: list[SpecRef | str] = [
        "ddi-c@2.5",
        "dcat:us",
        "dcat:ap-hvd",
        "cdif",
        "croissant@1.0",
        "croissant@1.1",
        "fairschema",
    ]
    matrix = assessor.build_matrix(specs)

    md = matrix.to_markdown()
    assert "ddi-c@2.5" in md
    assert "croissant@1.1" in md

    latex = matrix.to_latex()
    assert "\\begin{tabular}" in latex
    assert "\\end{tabular}" in latex

    sssom = assessor.export_sssom_tsv(["croissant@1.1", "dcat:ap-hvd"])
    assert "subject_id\tpredicate_id\tobject_id" in sssom
    assert "skos:exactMatch" in sssom
    assert "cr:Field/equivalentProperty" in sssom


def test_composite_profile_and_version_range_resolution() -> None:
    from dartfx.crosswalk.registry import MappingEntry, MappingOverride

    registry = MappingRegistry(load_plugins=False)
    resolved = registry.resolve_mappings("cdif@2.0:discovery,data_description")
    assert resolved["codelists.categories"].match == "closeMatch"
    assert resolved["statistics.summary"].match == "closeMatch"
    assert resolved["structure.variables"].requirement == "required"

    entry = MappingEntry(
        ir_path="structure.variables.concept_ref",
        target_path="cr:Field/equivalentProperty",
        match="exactMatch",
        since_version="1.1",
        profiles={"strict": MappingOverride(requirement="required")},
    )
    assert entry.resolve(SpecRef.parse("croissant@1.0")).match == "unmapped"
    assert entry.resolve(SpecRef.parse("croissant@1.1")).match == "exactMatch"


def test_same_spec_version_preservation_scoring() -> None:
    assessor = CompatibilityAssessor(MappingRegistry(load_plugins=False))

    # Same-spec versions with identical or strictly richer mappings preserve 100% fidelity
    ddi_c_25_to_26 = assessor.assess_specs("ddi-c@2.5", "ddi-c@2.6")
    assert ddi_c_25_to_26.fidelity_score == 1.0
    assert ddi_c_25_to_26.degraded == []
    assert ddi_c_25_to_26.lost == []

    ddi_l_33_to_40 = assessor.assess_specs("ddi-l@3.3", "ddi-l@4.0")
    ddi_l_40_to_33 = assessor.assess_specs("ddi-l@4.0", "ddi-l@3.3")
    assert ddi_l_33_to_40.fidelity_score == 1.0
    assert ddi_l_40_to_33.fidelity_score == 1.0

    # Backwards-compatible minor upgrade preserves 100%, while downgrade penalizes only lost 1.1 fields
    cr_10_to_11 = assessor.assess_specs("croissant@1.0", "croissant@1.1")
    cr_11_to_10 = assessor.assess_specs("croissant@1.1", "croissant@1.0")
    assert cr_10_to_11.fidelity_score == 1.0
    assert cr_10_to_11.degraded == []
    assert cr_11_to_10.fidelity_score < 1.0
    assert cr_11_to_10.degraded == []
    lost_paths = {d.ir_path for d in cr_11_to_10.lost}
    assert "structure.variables.concept_ref" in lost_paths
    assert "multilingual.i18n" in lost_paths
