"""Tests for automatic specification sniffing (detect_spec, engine integration, and CLI)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from dartfx.crosswalk import CrosswalkEngine, SpecRef, detect_spec
from dartfx.crosswalk.base import SpecReader
from dartfx.crosswalk.cli import app
from dartfx.crosswalk.ir.models import DescriptiveFacet, FairMetadataIR, IdentificationFacet

DDI_25_XML = """<?xml version="1.0" encoding="UTF-8"?>
<codeBook xmlns="ddi:codebook:2_5" version="2.5">
  <stdyDscr><citation><titlStmt><titl>Auto Sniff Survey</titl></titlStmt></citation></stdyDscr>
</codeBook>
"""

DDI_122_XML = """<?xml version="1.0" encoding="UTF-8"?>
<codeBook version="1.2.2">
  <stdyDscr><citation><titlStmt><titl>Legacy Survey</titl></titlStmt></citation></stdyDscr>
</codeBook>
"""

DDIL_33_XML = """<?xml version="1.0" encoding="UTF-8"?>
<DDIInstance xmlns="ddi:instance:3_3"><StudyUnit/></DDIInstance>
"""


def test_detect_spec_xml_formats() -> None:
    assert detect_spec(DDI_25_XML) == SpecRef(spec="ddi-c", version="2.5")
    assert detect_spec(DDI_122_XML) == SpecRef(spec="ddi-c", version="1.2.2")
    assert detect_spec(DDIL_33_XML) == SpecRef(spec="ddi-l", version="3.3")


def test_detect_spec_json_formats() -> None:
    fair = {"$schema": "https://highvaluedata.net/fair-data-schema", "title": "T", "properties": {}}
    assert detect_spec(fair) == SpecRef(spec="fairschema", version="1.0")
    assert detect_spec(json.dumps(fair)) == SpecRef(spec="fairschema", version="1.0")

    cr10 = {"@context": "https://mlcommons.org/croissant/1.0", "conformsTo": "http://mlcommons.org/croissant/1.0"}
    cr11 = {"@context": "https://mlcommons.org/croissant/1.1", "conformsTo": "http://mlcommons.org/croissant/1.1"}
    assert detect_spec(cr10) == SpecRef(spec="croissant", version="1.0")
    assert detect_spec(cr11) == SpecRef(spec="croissant", version="1.1")

    cdif = {
        "@context": {"schema": "https://schema.org/"},
        "schema:subjectOf": {"dcterms:conformsTo": [{"@id": "https://w3id.org/cdif/profiles/discovery"}]},
    }
    assert detect_spec(cdif) == SpecRef(spec="cdif", version="2.0", profile="discovery")

    socrata = {
        "id": "wg3w-h783",
        "name": "SF Police",
        "columns": [{"fieldName": "incident_id", "dataTypeName": "text"}],
    }
    assert detect_spec(socrata) == SpecRef(spec="socrata", version="2.1")

    nada_micro = {"doc_desc": {"idno": "D1"}, "study_desc": {"title_statement": {"idno": "S1", "title": "Survey"}}}
    assert detect_spec(nada_micro) == SpecRef(spec="nada", version="5.0")

    nada_doc = {"document_description": {"title_statement": {"idno": "DOC1", "title": "Report"}}}
    assert detect_spec(nada_doc) == SpecRef(spec="nada", version="5.0")

    nada_env = {"dataset": {"idno": "S1", "metadata": {"study_desc": {"title_statement": {"title": "Wrapped"}}}}}
    assert detect_spec(nada_env) == SpecRef(spec="nada", version="5.0")


def test_detect_spec_rdf_and_errors(tmp_path: Path) -> None:
    dcat_ttl = """
    @prefix dcat: <http://www.w3.org/ns/dcat#> .
    @prefix dct: <http://purl.org/dc/terms/> .
    <https://example.org/ds/1> a dcat:Dataset ; dct:title "My Dataset" .
    """
    assert detect_spec(dcat_ttl) == SpecRef(spec="dcat", version="3.0")

    hvd_ttl = (
        dcat_ttl
        + "\n@prefix dcatap: <http://data.europa.eu/r5r/> .\n"
        + "<https://example.org/ds/1> dcatap:hvdCategory <http://data.europa.eu/bna/c_ac64a52d> .\n"
    )
    assert detect_spec(hvd_ttl) == SpecRef(spec="dcat", version="3.0", profile="ap-hvd")

    p = tmp_path / "study.xml"
    p.write_text(DDI_25_XML, encoding="utf-8")
    assert detect_spec(p) == SpecRef(spec="ddi-c", version="2.5")
    assert detect_spec(str(p)) == SpecRef(spec="ddi-c", version="2.5")

    with pytest.raises(ValueError, match="Could not"):
        detect_spec("not a recognized metadata document")


def test_engine_and_plugin_sniff_and_auto_convert() -> None:
    engine = CrosswalkEngine(load_plugins=False)

    # Auto-detect in read(), convert(), assess_instance()
    ir = engine.read(DDI_25_XML)
    assert ir.descriptive.title == "Auto Sniff Survey"

    res = engine.convert(DDI_25_XML, target_spec="dcat")
    assert "Auto Sniff Survey" in res.output.serialize(format="turtle")

    rep = engine.assess_instance(DDI_25_XML, target_spec="dcat:ap-hvd")
    assert rep.source.startswith("ddi-c")

    # Custom SpecReader.sniff() hook takes precedence
    class CustomReader(SpecReader):
        spec_id = "custom"
        supported_versions = ("1.0",)

        def sniff(self, source: Any) -> Any:
            if isinstance(source, dict) and source.get("magic") == "CUSTOM":
                return "custom@1.0"
            return None

        def read(self, source: Any, **options: Any) -> FairMetadataIR:
            _ = options
            return FairMetadataIR(
                identification=IdentificationFacet(id="c1"),
                descriptive=DescriptiveFacet(title=str(source.get("title", "Custom"))),
            )

    engine.register_reader(CustomReader())
    assert engine.detect_spec({"magic": "CUSTOM", "title": "Hello"}) == SpecRef(spec="custom", version="1.0")
    custom_ir = engine.read({"magic": "CUSTOM", "title": "Hello"})
    assert custom_ir.descriptive.title == "Hello"


def test_cli_detect_and_optional_from(tmp_path: Path) -> None:
    runner = CliRunner()
    in_xml = tmp_path / "study.xml"
    in_xml.write_text(DDI_25_XML, encoding="utf-8")

    res_det = runner.invoke(app, ["detect", str(in_xml)])
    assert res_det.exit_code == 0
    assert "ddi-c@2.5" in res_det.stdout

    res_det_json = runner.invoke(app, ["detect", str(in_xml), "--json"])
    assert res_det_json.exit_code == 0
    parsed = json.loads(res_det_json.stdout)
    assert parsed["spec"] == "ddi-c"
    assert parsed["version"] == "2.5"

    out_ttl = tmp_path / "study.ttl"
    res_conv = runner.invoke(app, ["convert", str(in_xml), "--to", "dcat", "-o", str(out_ttl)])
    assert res_conv.exit_code == 0
    assert "Auto Sniff Survey" in out_ttl.read_text(encoding="utf-8")

    res_assess = runner.invoke(app, ["assess", str(in_xml), "--to", "dcat:ap-hvd"])
    assert res_assess.exit_code == 0
    assert "ddi-c" in res_assess.stdout


def test_ir_writers_for_ddi_lifecycle_and_ddi_cdi() -> None:
    from dartfx.crosswalk.ir.models import DistributionFile, DistributionsFacet, StructureFacet, VariableField

    ir = FairMetadataIR(
        identification=IdentificationFacet(id="NADA_TEST_1", landing_page="https://example.org/study/1"),
        descriptive=DescriptiveFacet(title="NADA IR Study"),
        distributions=DistributionsFacet(files=[DistributionFile(id="F1", name="data.csv")]),
        structure=StructureFacet(
            variables=[VariableField(id="V1", name="age", label="Age", file_id="F1", data_type="integer")]
        ),
    )
    engine = CrosswalkEngine(load_plugins=False)
    assert "ddi-l" in engine.list_writers()
    assert "ddi-cdi" in engine.list_writers()

    ddi4 = engine.write(ir, "ddi-l@4.0")
    assert ddi4 is not None

    ddi33_xml = engine.write(ir, "ddi-l@3.3")
    assert isinstance(ddi33_xml, str)
    assert "<" in ddi33_xml

    cdi_graph = engine.write(ir, "ddi-cdi@1.0")
    assert len(cdi_graph) > 0
