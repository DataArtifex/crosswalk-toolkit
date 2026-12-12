"""Tests for CrosswalkEngine.validate() across registered SpecValidators."""

from __future__ import annotations

from dartfx.crosswalk import CrosswalkEngine
from dartfx.utils.validation import ValidationReport


def test_engine_lists_all_validators() -> None:
    engine = CrosswalkEngine(load_plugins=False)
    assert set(engine.list_validators()) == {
        "cdif",
        "croissant",
        "dcat",
        "ddi-c",
        "ddi-cdi",
        "ddi-l",
        "fairschema",
    }


def test_engine_validate_dcat_and_profile_override() -> None:
    engine = CrosswalkEngine(load_plugins=False)
    ttl = """
    @prefix dcat: <http://www.w3.org/ns/dcat#> .
    @prefix dct: <http://purl.org/dc/terms/> .
    <https://example.org/ds/1> a dcat:Dataset ;
        dct:title "Test Dataset" ;
        dct:description "Description" ;
        dct:publisher <https://example.org/org> ;
        dcat:distribution <https://example.org/dist/1> .
    <https://example.org/dist/1> a dcat:Distribution ;
        dcat:accessURL <https://example.org/file.csv> .
    """
    report = engine.validate(ttl, spec="dcat:w3c")
    assert isinstance(report, ValidationReport)
    assert report.spec == "dcat@3.0:w3c"
    assert report.summary.valid is True


def test_engine_validate_croissant_and_fairschema() -> None:
    engine = CrosswalkEngine(load_plugins=False)
    cr = {"@context": "https://schema.org/", "@type": "sc:Dataset", "name": "Test CR"}
    cr_report = engine.validate(cr, spec="croissant@1.1")
    assert isinstance(cr_report, ValidationReport)
    assert cr_report.spec == "croissant@1.1"

    fs = {"title": "Test Schema", "type": "object", "properties": {"a": {"type": "string"}}}
    fs_report = engine.validate(fs, spec="fairschema", profile="recommended")
    assert isinstance(fs_report, ValidationReport)
    assert fs_report.spec == "fairschema@1.0"
