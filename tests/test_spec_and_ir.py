"""Tests for SpecRef parsing and FairMetadataIR."""

from __future__ import annotations

from dartfx.crosswalk.ir.models import (
    DescriptiveFacet,
    FairMetadataIR,
    IdentificationFacet,
    VariableField,
    allocate_variables_per_file,
    pick_text,
)
from dartfx.crosswalk.spec import SpecRef


def test_specref_parse_and_resolve() -> None:
    ref1 = SpecRef.parse("dcat@3.0:ap-hvd")
    assert ref1.spec == "dcat"
    assert ref1.version == "3.0"
    assert ref1.profile == "ap-hvd"
    assert str(ref1) == "dcat@3.0:ap-hvd"

    ref2 = SpecRef.parse("ddi_codebook")
    assert ref2.spec == "ddi-c"
    resolved = ref2.resolved()
    assert resolved.version == "2.6"

    ref3 = SpecRef.parse("croissant")
    assert ref3.spec == "croissant"
    assert ref3.resolved().version == "1.1"

    ref4 = SpecRef.parse("ddi-l")
    assert ref4.resolved().version == "4.0"

    ref5 = SpecRef.parse("dcat")
    assert str(ref5.resolved()) == "dcat@3.0:ap-hvd"


def test_ir_populated_paths_and_i18n() -> None:
    ir = FairMetadataIR(
        identification=IdentificationFacet(id="S1", doi="10.1234/s1"),
        descriptive=DescriptiveFacet(title={"en": "Survey", "fr": "Enquête"}),
    )
    assert pick_text(ir.descriptive.title, "fr") == "Enquête"
    paths = ir.populated_paths()
    assert "identification.id" in paths
    assert "identification.doi" in paths
    assert "descriptive.title" in paths
    assert "multilingual.i18n" in paths


def test_water_filling_variable_allocation() -> None:
    vars_list = [
        VariableField(id="V1", name="v1", file_id="F1"),
        VariableField(id="V2", name="v2", file_id="F1"),
        VariableField(id="V3", name="v3", file_id="F2"),
        VariableField(id="V4", name="v4", file_id="F2"),
        VariableField(id="V5", name="v5", file_id="F2"),
        VariableField(id="V6", name="v6", file_id="F2"),
    ]
    selected, stats = allocate_variables_per_file(vars_list, max_variables=4)
    assert len(selected) == 4
    assert stats["truncated"] is True
    assert stats["per_file"]["F1"]["included"] == 2
    assert stats["per_file"]["F2"]["included"] == 2
