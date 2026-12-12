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


def test_coverage_report_formats_and_domain_filter() -> None:
    import json

    from dartfx.crosswalk import CrosswalkEngine

    engine = CrosswalkEngine(load_plugins=False)
    rep = engine.generate_report(["ddi-c@2.6", "dcat:ap-hvd", "croissant@1.1", "fairschema"])

    assert rep.specs == ["ddi-c@2.6", "dcat@3.0:ap-hvd", "croissant@1.1", "fairschema@1.0"]
    assert len(rep.rows) >= 47
    assert len(rep.spec_summaries) == 4
    assert len(rep.domain_summaries) == len(rep.domains)

    # Check specific property row flags
    var_concept = next(r for r in rep.rows if r.ir_path == "structure.variables.concept_ref")
    assert var_concept.cells["croissant@1.1"].match == "exactMatch"
    assert var_concept.cells["dcat@3.0:ap-hvd"].match == "unmapped"
    sum_stats = next(r for r in rep.rows if r.ir_path == "statistics.summary")
    assert sum_stats.cells["croissant@1.1"].match == "exactMatch"
    q_intent = next(r for r in rep.rows if r.ir_path == "questions.intent")
    assert q_intent.domain == "questions"
    assert q_intent.cells["ddi-c@2.6"].match == "narrowMatch"
    desc_domains = {r.ir_path for r in rep.rows if r.domain == "descriptive"}
    assert {"descriptive.themes", "coverage.temporal", "coverage.spatial", "coverage.bboxes"}.issubset(desc_domains)
    hvd_leg = next(r for r in rep.rows if r.ir_path == "access_and_rights.applicable_legislation")
    assert hvd_leg.cells["dcat@3.0:ap-hvd"].requirement == "required"

    # JSON round-trip
    parsed = json.loads(rep.to_json())
    assert parsed["specs"] == rep.specs
    assert len(parsed["rows"]) == len(rep.rows)

    # CSV wide format
    csv_out = rep.to_csv()
    assert "domain,tier,ir_path,label,supported_specs,coverage_pct" in csv_out
    assert "croissant@1.1 [match]" in csv_out
    assert "structure.variables.concept_ref" in csv_out

    # Markdown with and without paths
    md_full = rep.to_markdown(include_paths=True)
    assert "## 1. Standards Coverage Summary" in md_full
    assert "## 3. Property-by-Standard Crosswalk Matrix" in md_full
    assert "cr:Field/equivalentProperty" in md_full
    assert "**[REQ]**" in md_full
    md_compact = rep.to_markdown(include_paths=False)
    assert "cr:Field/equivalentProperty" not in md_compact

    # Interactive HTML explorer
    html_out = rep.to_html(title="Custom Crosswalk Explorer")
    assert "<!DOCTYPE html>" in html_out
    assert "Custom Crosswalk Explorer" in html_out
    assert "structure.variables.concept_ref" in html_out
    assert "renderPropertyTable()" in html_out

    # Domain & tier filtering + practices score quantification
    struct_rep = engine.generate_report(["ddi-c@2.6", "fairschema"], domains=["structure", "codelists"])
    assert set(struct_rep.domains) == {"structure", "codelists"}
    assert all(r.domain in {"structure", "codelists"} for r in struct_rep.rows)

    prac_rep = engine.generate_report(["ddi-l@4.0", "ddi-cdi@1.0", "fairschema", "ddi-c@2.6", "dcat:us"])
    by_spec = {s.spec: s for s in prac_rep.spec_summaries}
    assert by_spec["ddi-l@4.0"].practices_score == 1.0
    assert (by_spec["fairschema@1.0"].practices_score or 0.0) > (by_spec["ddi-c@2.6"].practices_score or 0.0)
    assert (by_spec["ddi-c@2.6"].practices_score or 0.0) > (by_spec["dcat@3.0:us"].practices_score or 0.0)

    core_rep = engine.generate_report(["ddi-l@4.0", "fairschema"], tier="core")
    ext_rep = engine.generate_report(["ddi-l@4.0", "fairschema"], tier="extended")
    assert all(r.tier == "core" for r in core_rep.rows)
    assert all(r.tier == "extended" for r in ext_rep.rows)
    assert "practices.variable_cascade" in {r.ir_path for r in ext_rep.rows}
    assert "structure.variables.name" in {r.ir_path for r in core_rep.rows}

    # All versions & profiles with canonical defaults flagged separately
    all_rep = engine.generate_report(include_all_versions=True, include_all_profiles=True)
    assert "ddi-l@4.0" in all_rep.default_specs
    assert "ddi-l@3.3" not in all_rep.default_specs
    assert "ddi-l@3.3" in all_rep.specs
    assert "dcat@3.0:us" in all_rep.specs
    assert "cdif@2.0:discovery" in all_rep.specs
    # Plugin specs should never appear as both versionless and versioned duplicates
    spec_set = set(all_rep.specs)
    for base in ("socrata", "nada", "dataverse"):
        versioned = [s for s in spec_set if s.startswith(f"{base}@")]
        if versioned:
            assert base not in spec_set
            assert all(v in all_rep.default_specs for v in versioned[:1])
    all_html = all_rep.to_html()
    assert "secondary-spec-pills" in all_html
    assert "DEFAULT_SPEC_SET" in all_html
    assert "Defaults only" in all_html


def test_cli_report_command(tmp_path, monkeypatch) -> None:
    from typer.testing import CliRunner

    from dartfx.crosswalk.cli import app

    monkeypatch.chdir(tmp_path)
    runner = CliRunner()

    # Non-table format auto-writes to crosswalk_report.<ext> in current directory
    res_html = runner.invoke(
        app,
        ["report", "--specs", "ddi-c@2.6,croissant@1.1", "--format", "html"],
    )
    assert res_html.exit_code == 0, res_html.output
    auto_html = tmp_path / "crosswalk_report.html"
    assert auto_html.exists()
    assert "<!DOCTYPE html>" in auto_html.read_text(encoding="utf-8")

    # Table format prints to console by default
    res_table = runner.invoke(app, ["report", "--specs", "ddi-c@2.6,dcat:us", "--domains", "identification"])
    assert res_table.exit_code == 0, res_table.output
    assert "identification.doi" in res_table.output

    # Explicit '-o -' streams non-table format to stdout
    res_csv_stdout = runner.invoke(
        app, ["report", "--all", "--format", "csv", "--domains", "identification", "-o", "-"]
    )
    assert res_csv_stdout.exit_code == 0, res_csv_stdout.output
    assert "ddi-c@2.6 [match]" in res_csv_stdout.output
    assert "ddi-l@4.0 [match]" in res_csv_stdout.output
