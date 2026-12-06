"""Regression tests for QA edge cases across readers, writers, matrix, and CLI."""

from __future__ import annotations

from pathlib import Path

from rdflib import DCAT, DCTERMS, RDF, Graph, Literal, URIRef
from typer.testing import CliRunner

from dartfx.crosswalk import CrosswalkEngine, FairMetadataIR
from dartfx.crosswalk.cli import app
from dartfx.crosswalk.ir.models import (
    AccessAndRightsFacet,
    CodeCategory,
    CodeList,
    CoverageFacet,
    DescriptiveFacet,
    DistributionFile,
    DistributionsFacet,
    IdentificationFacet,
    MethodologyFacet,
    ProvenanceFacet,
    StructureFacet,
    TemporalRange,
    VariableField,
)


def test_croissant_reader_roundtrip_codelists_rai_and_single_dict() -> None:
    engine = CrosswalkEngine(load_plugins=False)
    ir = FairMetadataIR(
        identification=IdentificationFacet(id="CR_RT", doi="10.1234/cr.rt"),
        descriptive=DescriptiveFacet(title="Croissant RT", languages=["en", "fr"]),
        coverage=CoverageFacet(temporal=[TemporalRange(start="2020-01-01", end="2024-12-31")]),
        access_and_rights=AccessAndRightsFacet(access_rights="Public research use"),
        methodology=MethodologyFacet(sampling="Stratified sample", collection_mode="Interview"),
        distributions=DistributionsFacet(files=[DistributionFile(id="F1", name="survey.csv")]),
        structure=StructureFacet(
            variables=[
                VariableField(
                    id="V1",
                    name="sex",
                    file_id="F1",
                    data_type="string",
                    codelist_id="CL_SEX",
                    concept_ref="https://vocab.example.org/sex",
                )
            ]
        ),
        codelists={
            "CL_SEX": CodeList(
                id="CL_SEX",
                name="Sex",
                categories=[
                    CodeCategory(value="1", label="Male"),
                    CodeCategory(value="2", label="Female"),
                ],
            )
        },
        provenance=ProvenanceFacet(lineage_notes=["Cleaned with R 4.3"]),
    )

    cr11 = engine.write(ir, "croissant@1.1")
    ir_back = engine.read(cr11, "croissant@1.1")

    assert ir_back.identification.doi == "10.1234/cr.rt"
    assert ir_back.descriptive.languages == ["en", "fr"]
    assert ir_back.coverage.temporal
    assert ir_back.coverage.temporal[0].start == "2020-01-01"
    assert ir_back.coverage.temporal[0].end == "2024-12-31"
    assert ir_back.access_and_rights.access_rights == "Public research use"
    assert ir_back.methodology.sampling == "Stratified sample"
    assert ir_back.methodology.collection_mode == "Interview"
    assert ir_back.provenance.lineage_notes == ["Cleaned with R 4.3"]

    sex_var = ir_back.structure.variables[0]
    assert sex_var.codelist_id is not None
    assert sex_var.codelist_id in ir_back.codelists
    cats = ir_back.codelists[sex_var.codelist_id].categories
    assert [(c.value, c.label) for c in cats] == [("1", "Male"), ("2", "Female")]

    # Single-dict compacted JSON-LD (non-list distribution, recordSet, field, sameAs)
    compact = {
        "@id": "COMPACT_1",
        "name": "Compact Croissant",
        "conformsTo": "http://mlcommons.org/croissant/1.1",
        "sameAs": ["https://doi.org/10.9999/compact"],
        "distribution": {"@id": "f1", "name": "data.csv", "encodingFormat": "text/csv"},
        "recordSet": {
            "@id": "rs1",
            "name": "rs1",
            "field": {"@id": "rs1/col1", "name": "col1", "dataType": "sc:Integer"},
        },
    }
    ir_compact = engine.read(compact, "croissant@1.1")
    assert ir_compact.identification.doi == "10.9999/compact"
    assert len(ir_compact.distributions.files) == 1
    assert ir_compact.structure.variables[0].data_type == "integer"


def test_fairschema_reader_resolves_defs_ref_and_allof_codelists() -> None:
    engine = CrosswalkEngine(load_plugins=False)
    schema_dict = {
        "$schema": "https://highvaluedata.net/fair-data-schema",
        "$id": "FS_DEFS",
        "title": "Defs Test",
        "$defs": {
            "YesNo": {
                "type": "string",
                "oneOf": [
                    {"const": "1", "title": "Yes"},
                    {"const": "0", "title": "No"},
                ],
            }
        },
        "properties": {
            "consent": {"$ref": "#/$defs/YesNo", "fair:label": "Consent"},
            "opt_in": {"allOf": [{"$ref": "#/$defs/YesNo"}], "fair:label": "Opt In"},
        },
    }
    ir = engine.read(schema_dict, "fairschema")
    assert len(ir.structure.variables) == 2
    for v in ir.structure.variables:
        assert v.codelist_id is not None
        cats = ir.codelists[v.codelist_id].categories
        assert [(c.value, c.label) for c in cats] == [("1", "Yes"), ("0", "No")]


def test_cdif_reader_handles_single_dict_compaction() -> None:
    engine = CrosswalkEngine(load_plugins=False)
    cdif_compact = {
        "@id": "urn:cdif:compact",
        "schema:name": "Compact CDIF",
        "schema:distribution": {"@id": "F1", "schema:name": "f.csv"},
        "schema:variableMeasured": {"@id": "V1", "schema:name": "age", "schema:unitText": "years"},
    }
    ir = engine.read(cdif_compact, "cdif")
    assert len(ir.distributions.files) == 1
    assert ir.distributions.files[0].name == "f.csv"
    assert len(ir.structure.variables) == 1
    assert ir.structure.variables[0].name == "age"
    assert ir.structure.variables[0].unit == "years"


def test_matrix_latex_escaping_csv_and_engine_assess() -> None:
    engine = CrosswalkEngine(load_plugins=False)
    rep = engine.assess("ddi-c@2.6", "cdif@2.0:data_description")
    assert rep.evaluated_count > 0

    mat = engine.generate_matrix(["ddi-c@2.6", "cdif@2.0:data_description"])
    latex = mat.to_latex()
    assert r"cdif@2.0:data\_description" in latex
    assert "data_description" not in latex.replace(r"data\_description", "")

    csv_text = mat.to_csv()
    assert "Source \\ Target" in csv_text
    assert "cdif@2.0:data_description" in csv_text


def test_dcat_writer_non_uri_hvd_and_reader_dataset_uri() -> None:
    engine = CrosswalkEngine(load_plugins=False)
    ir = FairMetadataIR(
        identification=IdentificationFacet(id="HVD_LIT"),
        descriptive=DescriptiveFacet(title="HVD Literal Test"),
        access_and_rights=AccessAndRightsFacet(
            applicable_legislation=["EU Regulation 2023/138"],
            hvd_categories=["Geospatial"],
        ),
    )
    g = engine.write(ir, "dcat:ap-hvd")
    ttl = g.serialize(format="turtle")
    assert "EU Regulation 2023/138" in ttl
    assert "Geospatial" in ttl

    # Multi-dataset catalog graph selection via dataset_uri
    cat = Graph()
    ds1 = URIRef("https://example.org/ds/1")
    ds2 = URIRef("https://example.org/ds/2")
    cat.add((ds1, RDF.type, DCAT.Dataset))
    cat.add((ds1, DCTERMS.title, Literal("First Dataset")))
    cat.add((ds2, RDF.type, DCAT.Dataset))
    cat.add((ds2, DCTERMS.title, Literal("Second Dataset")))

    ir2 = engine.read(cat, "dcat", dataset_uri="https://example.org/ds/2")
    assert ir2.descriptive.title == "Second Dataset"


def test_cli_cdif_turtle_and_clean_errors(tmp_path: Path) -> None:
    runner = CliRunner()
    in_xml = tmp_path / "study.xml"
    in_xml.write_text(
        '<?xml version="1.0"?><codeBook version="2.6" xmlns="ddi:codebook:2_6">'
        "<stdyDscr><citation><titlStmt><titl>CLI Turtle</titl></titlStmt></citation></stdyDscr>"
        "</codeBook>",
        encoding="utf-8",
    )

    out_ttl = tmp_path / "study.cdif.ttl"
    res_cdif = runner.invoke(
        app,
        ["convert", str(in_xml), "--to", "cdif:discovery", "--rdf-format", "turtle", "-o", str(out_ttl)],
    )
    assert res_cdif.exit_code == 0
    ttl_text = out_ttl.read_text(encoding="utf-8")
    assert "CLI Turtle" in ttl_text
    assert not ttl_text.lstrip().startswith("{")

    # Missing file -> exit code 1 with clean error message
    res_missing = runner.invoke(app, ["convert", str(tmp_path / "nope.xml"), "--to", "dcat"])
    assert res_missing.exit_code == 1
    assert "Error:" in res_missing.stdout

    # Default matrix outputs Rich console table (not Markdown pipes)
    res_table = runner.invoke(app, ["matrix", "--specs", "ddi-c@2.6,dcat:ap-hvd"])
    assert res_table.exit_code == 0
    assert "Cross-Specification Compatibility Matrix" in res_table.stdout
    assert "100%" in res_table.stdout

    res_csv = runner.invoke(app, ["matrix", "--specs", "ddi-c@2.6,dcat:ap-hvd", "--format", "csv", "-o", "-"])
    assert res_csv.exit_code == 0
    assert "Source \\ Target" in res_csv.stdout

    # Auto-write to current directory when --format != table and -o is omitted
    import os

    prev_cwd = os.getcwd()
    try:
        os.chdir(tmp_path)
        res_all = runner.invoke(app, ["matrix", "--all", "--format", "csv"])
    finally:
        os.chdir(prev_cwd)
    assert res_all.exit_code == 0
    auto_csv = (tmp_path / "crosswalk_matrix.csv").read_text(encoding="utf-8")
    assert "ddi-l@3.3" in auto_csv
    assert "ddi-l@4.0" in auto_csv
    assert "croissant@1.0" in auto_csv
    assert "croissant@1.1" in auto_csv
