"""End-to-end conversion, round-trip, fast-path bridge, and CLI tests for dartfx-crosswalk."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from dartfx.crosswalk import CrosswalkEngine
from dartfx.crosswalk.cli import app

SAMPLE_DDI_XML = """<?xml version="1.0" encoding="UTF-8"?>
<codeBook version="2.5" ID="SYNTH_2025" xml:lang="en" xmlns="ddi:codebook:2_5">
  <stdyDscr>
    <citation>
      <titlStmt>
        <titl>Synthetic Household Survey 2025</titl>
        <IDNo agency="doi">10.1234/synth.2025</IDNo>
      </titlStmt>
      <rspStmt>
        <AuthEnty affiliation="Example Institute">Jane Researcher</AuthEnty>
      </rspStmt>
      <distStmt>
        <distrbtr>Example Data Archive</distrbtr>
        <distDate date="2025-05-01">2025-05-01</distDate>
      </distStmt>
      <verStmt><version>1.0.0</version></verStmt>
    </citation>
    <stdyInfo>
      <subject><keyword>household</keyword><topcClas>Demographics</topcClas></subject>
      <abstract>Synthetic survey for crosswalk testing.</abstract>
      <sumDscr>
        <timePrd event="start" date="2025-01-01">2025-01-01</timePrd>
        <timePrd event="end" date="2025-03-31">2025-03-31</timePrd>
        <nation abbr="KEN">Kenya</nation>
        <universe>All households</universe>
      </sumDscr>
    </stdyInfo>
    <method>
      <dataColl>
        <sampProc>Stratified two-stage cluster sample</sampProc>
        <collMode>CAPI</collMode>
      </dataColl>
    </method>
    <dataAccs>
      <useStmt><conditions>https://creativecommons.org/licenses/by/4.0/</conditions></useStmt>
    </dataAccs>
  </stdyDscr>
  <fileDscr ID="F1" URI="https://example.org/data/hh.csv">
    <fileTxt><fileName>hh.csv</fileName><fileCont>Household file</fileCont></fileTxt>
  </fileDscr>
  <dataDscr>
    <var ID="V1" name="hh_id" files="F1" dcml="0">
      <labl>Household ID</labl>
      <varFormat type="numeric"/>
    </var>
    <var ID="V2" name="sex" files="F1">
      <labl>Sex of Respondent</labl>
      <qstn><qstnLit>What is the respondent's sex?</qstnLit></qstn>
      <concept vocabURI="https://vocab.example.org/sex">Biological Sex</concept>
      <catgry><catValu>1</catValu><labl>Female</labl></catgry>
      <catgry><catValu>2</catValu><labl>Male</labl></catgry>
      <catgry missing="Y"><catValu>9</catValu><labl>Refused</labl></catgry>
      <varFormat type="numeric"/>
    </var>
  </dataDscr>
</codeBook>
"""


def test_ddic_to_all_targets_and_croissant_1_1() -> None:
    engine = CrosswalkEngine(load_plugins=False)

    # 1. DDI-C -> DCAT (US & AP-HVD)
    res_dcat = engine.convert(SAMPLE_DDI_XML, "ddi-c@2.5", "dcat:us")
    ttl = res_dcat.output.serialize(format="turtle")
    assert "Synthetic Household Survey 2025" in ttl
    assert any(d.ir_path == "structure.variables" for d in res_dcat.report.lost)

    res_hvd = engine.convert(SAMPLE_DDI_XML, "ddi-c@2.5", "dcat:ap-hvd")
    missing_req = {d.ir_path for d in res_hvd.report.missing_required}
    assert "access_and_rights.applicable_legislation" in missing_req

    # 2. DDI-C -> CDIF 2.0
    res_cdif = engine.convert(SAMPLE_DDI_XML, "ddi-c", "cdif:complete", format="json-ld")
    cdif_json = json.loads(res_cdif.output)
    assert cdif_json["schema:name"] == "Synthetic Household Survey 2025"

    # 3. DDI-C -> Croissant 1.0 vs 1.1
    res_cr10 = engine.convert(SAMPLE_DDI_XML, "ddi-c", "croissant@1.0")
    assert res_cr10.output["conformsTo"] == "http://mlcommons.org/croissant/1.0"

    res_cr11 = engine.convert(SAMPLE_DDI_XML, "ddi-c", "croissant@1.1")
    assert res_cr11.output["conformsTo"] == "http://mlcommons.org/croissant/1.1"
    rs_fields = res_cr11.output["recordSet"][0]["field"]
    sex_field = next(f for f in rs_fields if f["name"] == "sex")
    eq_prop = sex_field.get("equivalentProperty") or sex_field.get("cr:equivalentProperty")
    assert eq_prop in ("https://vocab.example.org/sex", ["https://vocab.example.org/sex"])
    assert res_cr11.report.fidelity_score > res_cr10.report.fidelity_score


def test_fairschema_roundtrip_and_direct_bridges() -> None:
    engine = CrosswalkEngine(load_plugins=False)

    # DDI-C -> FAIRSchema -> DDI-C
    res_fs = engine.convert(SAMPLE_DDI_XML, "ddi-c", "fairschema")
    schema = res_fs.output
    assert "sex" in schema.properties
    assert schema.properties["sex"].fair_concept_ref == "https://vocab.example.org/sex"
    assert schema.properties["sex"].model_dump(by_alias=True)["fair:missingValues"] == ["9"]

    res_ddi = engine.convert(schema, "fairschema", "ddi-c")
    assert "<titl>Synthetic Household Survey 2025</titl>" in res_ddi.output
    assert 'vocabURI="https://vocab.example.org/sex"' in res_ddi.output

    # Croissant 1.1 -> FAIRSchema
    cr11 = engine.convert(SAMPLE_DDI_XML, "ddi-c", "croissant@1.1").output
    res_cr_fs = engine.convert(cr11, "croissant@1.1", "fairschema")
    assert res_cr_fs.output.properties["sex"].fair_concept_ref == "https://vocab.example.org/sex"

    # Direct fast-path bridges: ddi-c -> ddi-cdi and ddi-c -> ddi-l
    res_cdi = engine.convert(SAMPLE_DDI_XML, "ddi-c", "ddi-cdi")
    assert res_cdi.report.strategy == "direct"
    assert len(res_cdi.output) > 0

    res_ddil = engine.convert(SAMPLE_DDI_XML, "ddi-c", "ddi-l@3.3")
    assert res_ddil.report.strategy == "direct"
    assert res_ddil.output is not None


def test_cli_commands(tmp_path: Path) -> None:
    runner = CliRunner()

    res_specs = runner.invoke(app, ["specs"])
    assert res_specs.exit_code == 0
    assert "croissant" in res_specs.stdout

    in_xml = tmp_path / "study.xml"
    in_xml.write_text(SAMPLE_DDI_XML, encoding="utf-8")
    out_cr = tmp_path / "study.croissant.jsonld"
    out_rep = tmp_path / "report.json"

    res_conv = runner.invoke(
        app,
        ["convert", str(in_xml), "--from", "ddi-c", "--to", "croissant@1.1", "-o", str(out_cr), "-r", str(out_rep)],
    )
    assert res_conv.exit_code == 0
    assert "http://mlcommons.org/croissant/1.1" in out_cr.read_text(encoding="utf-8")
    assert "fidelity_score" in out_rep.read_text(encoding="utf-8")

    res_matrix = runner.invoke(
        app, ["matrix", "--specs", "ddi-c,dcat:ap-hvd,croissant@1.1", "--format", "latex", "-o", "-"]
    )
    assert res_matrix.exit_code == 0
    assert "\\begin{tabular}" in res_matrix.stdout


def test_fairschema_multi_file_variable_collision_and_filter() -> None:
    from dartfx.crosswalk.ir.models import (
        DescriptiveFacet,
        DistributionFile,
        DistributionsFacet,
        FairMetadataIR,
        IdentificationFacet,
        StructureFacet,
        VariableField,
    )
    from dartfx.crosswalk.writers.fairschema import FairSchemaWriter

    ir = FairMetadataIR(
        identification=IdentificationFacet(id="multi-file-test"),
        descriptive=DescriptiveFacet(title="Multi-file test"),
        distributions=DistributionsFacet(
            files=[
                DistributionFile(id="F1", name="household.csv"),
                DistributionFile(id="F2", name="person.csv"),
            ]
        ),
        structure=StructureFacet(
            variables=[
                VariableField(id="V1", name="id", file_id="F1", data_type="string", nullable=False),
                VariableField(id="V2", name="id", file_id="F2", data_type="integer", nullable=False),
            ]
        ),
    )
    writer = FairSchemaWriter()
    full_schema = writer.write(ir, as_dict=True)
    assert "id" in full_schema["properties"]
    assert "F2_id" in full_schema["properties"]
    assert full_schema["properties"]["id"]["type"] == "string"
    assert full_schema["properties"]["F2_id"]["type"] == "integer"

    f2_only = writer.write(ir, as_dict=True, file_id="F2")
    assert list(f2_only["properties"].keys()) == ["id"]
    assert f2_only["properties"]["id"]["type"] == "integer"


def test_include_variables_max_variables_and_ddil_packaging() -> None:
    engine = CrosswalkEngine(load_plugins=False)

    # Croissant 1.1 with include_variables=False
    res_cr_no_vars = engine.convert(SAMPLE_DDI_XML, "ddi-c", "croissant@1.1", include_variables=False)
    assert not res_cr_no_vars.output.get("recordSet")

    # FAIRSchema with include_variables=False and max_variables=1
    res_fs_no_vars = engine.convert(SAMPLE_DDI_XML, "ddi-c", "fairschema", as_dict=True, include_variables=False)
    assert res_fs_no_vars.output["properties"] == {}
    res_fs_one = engine.convert(SAMPLE_DDI_XML, "ddi-c", "fairschema", as_dict=True, max_variables=1)
    assert len(res_fs_one.output["properties"]) == 1

    # DDI-Codebook with include_variables=False
    res_ddic_no_vars = engine.convert(SAMPLE_DDI_XML, "ddi-c", "ddi-c@2.6", include_variables=False)
    assert "<dataDscr" not in res_ddic_no_vars.output

    # DDI-Lifecycle 3.3 and 4.0 packaging="instance" vs "resource_package" + include_variables=False
    res_l33_rp = engine.convert(SAMPLE_DDI_XML, "ddi-c", "ddi-l@3.3", packaging="resource_package")
    assert "ResourcePackage" in res_l33_rp.output
    assert "StudyUnit" not in res_l33_rp.output

    res_l33_no_vars = engine.convert(SAMPLE_DDI_XML, "ddi-c", "ddi-l@3.3", include_variables=False)
    assert "LogicalProduct" not in res_l33_no_vars.output

    res_l40_rp = engine.convert(SAMPLE_DDI_XML, "ddi-c", "ddi-l@4.0", packaging="resource_package")
    assert len(res_l40_rp.output.resource_package_reference) == 1
    assert len(res_l40_rp.output.study_unit_reference) == 0

    # DDI-CDI with include_variables=False
    res_cdi_no_vars = engine.convert(SAMPLE_DDI_XML, "ddi-c", "ddi-cdi", include_variables=False)
    assert "InstanceVariable" not in res_cdi_no_vars.output.serialize(format="turtle")
