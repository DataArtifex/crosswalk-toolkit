"""Tests for DDI-Lifecycle 3.3 & 4.0 sniffing, reader, and version bridge."""

from __future__ import annotations

import pytest

from dartfx.crosswalk import CrosswalkEngine, detect_spec
from dartfx.crosswalk.ir.models import pick_text
from tests.test_conversions import SAMPLE_DDI_XML

ddil_mod = pytest.importorskip("dartfx.ddi.ddilifecycle.model_3_3")
from dartfx.ddi.ddilifecycle import model, model_3_3, to_ddi33_xml  # noqa: E402


def test_sniff_ddi_lifecycle_33_and_40_xml_and_models() -> None:
    xml_40 = '<DDIInstance xmlns="https://ddialliance.org/ddi"><URN>urn:ddi:org.example:D1:1.0</URN></DDIInstance>'
    assert str(detect_spec(xml_40)) == "ddi-l@4.0"

    xml_33 = '<ddi:FragmentInstance xmlns:ddi="ddi:instance:3_3"><ddi:Fragment/></ddi:FragmentInstance>'
    assert str(detect_spec(xml_33)) == "ddi-l@3.3"

    v33 = model_3_3.Variable(
        agency="org.example",
        id="V1",
        version="1.0.0",
        urn="urn:ddi:org.example:V1:1.0.0",
    )
    assert str(detect_spec(v33)) == "ddi-l@3.3"

    v40 = model.Variable(
        agency="org.example",
        id="V1",
        version="1.0.0",
        urn="urn:ddi:org.example:V1:1.0.0",
    )
    assert str(detect_spec(v40)) == "ddi-l@4.0"


def test_ddi_lifecycle_version_bridge_33_and_40() -> None:
    engine = CrosswalkEngine(load_plugins=False)

    # 3.3 model -> 4.0 model via direct bridge (auto-sniffing source)
    v33 = model_3_3.Variable(
        agency="org.example",
        id="V10",
        version="1.0.0",
        urn="urn:ddi:org.example:V10:1.0.0",
        is_weight=True,
        label=[model.LangString(language="en", value="Survey Weight")],
    )
    res_to_40 = engine.convert(v33, target_spec="ddi-l@4.0")
    assert res_to_40.report.strategy == "direct"
    assert type(res_to_40.output) is model.Variable
    assert res_to_40.output.is_weight is True

    # 4.0 model -> 3.3 XML via direct bridge
    res_to_33_xml = engine.convert(res_to_40.output, target_spec="ddi-l@3.3", as_xml=True, wrap_fragment=True)
    assert res_to_33_xml.report.strategy == "direct"
    assert "ddi:instance:3_3" in res_to_33_xml.output
    assert 'isWeight="true"' in res_to_33_xml.output

    # 3.3 XML -> 4.0 model via direct bridge
    xml_str = to_ddi33_xml(v33, pretty=True, wrap_fragment=True)
    res_xml_to_40 = engine.convert(xml_str, target_spec="ddi-l@4.0")
    assert type(res_xml_to_40.output) is model.Variable
    assert res_xml_to_40.output.id == "V10"

    # 4.0-only field triggers compatibility warning (non-strict) and ValueError (strict=True)
    pop = model.Population(
        agency="org.example",
        id="P1",
        version="1.0.0",
        urn="urn:ddi:org.example:P1:1.0.0",
    )
    v40_only = model.Variable(
        agency="org.example",
        id="V20",
        version="1.0.0",
        urn="urn:ddi:org.example:V20:1.0.0",
        population_reference=[pop],
    )
    res_warn = engine.convert(v40_only, target_spec="ddi-l@3.3", as_xml=False, strict=False)
    assert any("population_reference" in w for w in res_warn.report.warnings)

    with pytest.raises(ValueError, match="DDI 4.0-only"):
        engine.convert(v40_only, target_spec="ddi-l@3.3", as_xml=False, strict=True)


def test_ddi_lifecycle_reader_and_cross_spec_exports() -> None:
    engine = CrosswalkEngine(load_plugins=False)
    assert "ddi-l" in engine.list_readers()
    assert ("ddi-l", "ddi-l") in engine.list_bridges()

    # Generate real DDI-L 3.3 XML from DDI-Codebook, then read it back via DdiLifecycleReader
    ddi33_xml = engine.convert(SAMPLE_DDI_XML, "ddi-c@2.5", "ddi-l@3.3").output
    assert str(detect_spec(ddi33_xml)) == "ddi-l@3.3"

    ir = engine.read(ddi33_xml)
    assert ir.provenance.source_spec == "ddi-l"
    assert ir.provenance.source_version == "3.3"
    assert pick_text(ir.descriptive.title) == "Synthetic Household Survey 2025"
    var_names = {v.name for v in ir.structure.variables}
    assert {"hh_id", "sex"}.issubset(var_names)

    # Convert DDI-L 3.3 XML directly to Croissant 1.1 and FAIRSchema via IR hub (auto-detected)
    res_cr = engine.convert(ddi33_xml, target_spec="croissant@1.1")
    assert res_cr.output["conformsTo"] == "http://mlcommons.org/croissant/1.1"
    assert res_cr.output["name"] == "Synthetic Household Survey 2025"

    res_fs = engine.convert(ddi33_xml, target_spec="fairschema")
    assert "sex" in res_fs.output.properties


def test_ddic_to_ddil4_to_ddic_study_metadata_preservation() -> None:
    xml_data = """<?xml version="1.0" encoding="UTF-8"?>
<codeBook xmlns="ddi:codebook:2_5">
  <stdyDscr>
    <citation>
      <titlStmt>
        <titl>Enquête électorale française 2024 (ENEF 2024), Vague 1</titl>
        <IDNo>doi:10.21410/7E4/AFCJAY</IDNo>
      </titlStmt>
      <rspStmt>
        <AuthEnty>Sciences Po, CEVIPOF, CNRS</AuthEnty>
      </rspStmt>
      <prodStmt>
        <producer>Ipsos France</producer>
      </prodStmt>
      <distStmt>
        <distrbtr>data.sciencespo</distrbtr>
        <contact email="info.cdsp@sciencespo.fr">Sciences Po, CDSP, CNRS</contact>
      </distStmt>
    </citation>
    <stdyInfo>
      <subject>
        <keyword>Social Sciences</keyword>
        <topcClas>POLITICS</topcClas>
      </subject>
      <abstract>Ce dispositif de suivi et de mesure de l'opinion.</abstract>
      <sumDscr>
        <timePrd date="2023-06" event="start"/>
        <timePrd date="2023-06" event="end"/>
        <nation>France</nation>
        <geogUnit>France métropolitaine</geogUnit>
        <universe>Électeurs en France métropolitaine</universe>
      </sumDscr>
    </stdyInfo>
    <method>
      <dataColl>
        <dataCollector>Ipsos France</dataCollector>
        <sampProc>Non-probability: Quota</sampProc>
        <collMode>Self-administered questionnaire: Web-based (CAWI)</collMode>
        <weight>Liste de variables de redressement utilisées.</weight>
      </dataColl>
    </method>
  </stdyDscr>
</codeBook>"""
    engine = CrosswalkEngine(load_plugins=False)
    study_unit = engine.convert(xml_data, "ddi-c@2.5", "ddi-l@4.0").output

    ir = engine.read(study_unit)
    assert ir.identification.doi == "doi:10.21410/7E4/AFCJAY"
    assert pick_text(ir.descriptive.title) == "Enquête électorale française 2024 (ENEF 2024), Vague 1"
    assert pick_text(ir.descriptive.abstract) == "Ce dispositif de suivi et de mesure de l'opinion."
    assert ir.descriptive.keywords == ["Social Sciences"]
    assert ir.descriptive.themes == ["POLITICS"]
    assert [c.name for c in ir.agents.creators] == ["Sciences Po, CEVIPOF, CNRS"]
    assert {p.name for p in ir.agents.publishers} == {"Ipsos France", "data.sciencespo"}
    assert len(ir.agents.contact_points) == 1
    assert ir.agents.contact_points[0].name == "Sciences Po, CDSP, CNRS"
    assert ir.agents.contact_points[0].email == "info.cdsp@sciencespo.fr"
    assert len(ir.coverage.temporal) == 1
    assert ir.coverage.temporal[0].start == "2023-06"
    assert ir.coverage.temporal[0].end == "2023-06"
    assert ir.coverage.spatial_names == ["France", "France métropolitaine"]
    assert pick_text(ir.coverage.universe) == "Électeurs en France métropolitaine"
    assert pick_text(ir.methodology.sampling) == "Non-probability: Quota"
    assert pick_text(ir.methodology.collection_mode) == "Self-administered questionnaire: Web-based (CAWI)"
    assert ir.methodology.data_collector == "Ipsos France"
    assert pick_text(ir.methodology.weighting) == "Liste de variables de redressement utilisées."

    ddic_xml = engine.convert(study_unit, target_spec="ddi-c@2.6").output
    for expected_tag in (
        "<IDNo",
        "<distrbtr>",
        "<contact",
        "<keyword>",
        "<topcClas>",
        "<timePrd",
        "<nation>",
        "<universe>",
        "<dataCollector>",
        "<sampProc>",
        "<collMode>",
        "<weight>",
    ):
        assert expected_tag in ddic_xml
