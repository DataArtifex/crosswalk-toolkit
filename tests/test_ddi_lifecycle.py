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
