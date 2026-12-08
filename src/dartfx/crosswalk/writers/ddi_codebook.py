"""DDI-Codebook 2.5 XML writer from FairMetadataIR."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Any

from dartfx.crosswalk.base import SpecWriter
from dartfx.crosswalk.ir.models import FairMetadataIR, pick_text


def _sub(parent: ET.Element, tag: str, text: str | None = None, **attrib: str) -> ET.Element:
    el = ET.SubElement(parent, tag, {k: v for k, v in attrib.items() if v is not None})
    if text is not None:
        el.text = text
    return el


class DdiCodebookWriter(SpecWriter):
    """Writes ``FairMetadataIR`` to a DDI-Codebook (2.6 / 2.5) XML string (or ``codeBookType``)."""

    spec_id = "ddi-c"
    supported_versions = ("2.6", "2.5")

    def write(
        self,
        ir: FairMetadataIR,
        version: str | None = None,
        profile: str | None = None,
        **options: Any,
    ) -> Any:
        """Serialize ``ir`` into DDI-Codebook 2.6 or 2.5 XML (or ``codeBookType`` if ``as_model=True``)."""
        _ = profile
        ver = (version or "2.6").strip()
        ns = "ddi:codebook:2_5" if ver.startswith("2.5") else "ddi:codebook:2_6"
        ET.register_namespace("", ns)
        root = ET.Element(f"{{{ns}}}codeBook", {"version": ver, "ID": ir.identification.id})
        if ir.descriptive.languages:
            root.set("xml:lang", ir.descriptive.languages[0])

        stdy = _sub(root, f"{{{ns}}}stdyDscr")
        cit = _sub(stdy, f"{{{ns}}}citation")
        titl_stmt = _sub(cit, f"{{{ns}}}titlStmt")
        _sub(titl_stmt, f"{{{ns}}}titl", pick_text(ir.descriptive.title) or ir.identification.id)
        if ir.identification.doi:
            _sub(titl_stmt, f"{{{ns}}}IDNo", ir.identification.doi, agency="doi")

        if ir.agents.creators:
            rsp = _sub(cit, f"{{{ns}}}rspStmt")
            for a in ir.agents.creators:
                _sub(rsp, f"{{{ns}}}AuthEnty", a.name, **({"affiliation": a.affiliation} if a.affiliation else {}))

        if ir.agents.publishers or ir.agents.contact_points or ir.provenance.date_published:
            dist = _sub(cit, f"{{{ns}}}distStmt")
            for p in ir.agents.publishers:
                _sub(dist, f"{{{ns}}}distrbtr", p.name)
            for c in ir.agents.contact_points:
                _sub(dist, f"{{{ns}}}contact", c.name, **({"email": c.email} if c.email else {}))
            if ir.provenance.date_published:
                _sub(dist, f"{{{ns}}}distDate", ir.provenance.date_published, date=ir.provenance.date_published)

        if ir.agents.funders or ir.provenance.date_created:
            prod = _sub(cit, f"{{{ns}}}prodStmt")
            for f in ir.agents.funders:
                _sub(prod, f"{{{ns}}}fundAg", f.name)
            if ir.provenance.date_created:
                _sub(prod, f"{{{ns}}}prodDate", ir.provenance.date_created, date=ir.provenance.date_created)

        if ir.identification.version:
            ver_stmt = _sub(cit, f"{{{ns}}}verStmt")
            _sub(ver_stmt, f"{{{ns}}}version", ir.identification.version)

        if ir.access_and_rights.citation:
            _sub(cit, f"{{{ns}}}biblCit", pick_text(ir.access_and_rights.citation))

        stdy_info = _sub(stdy, f"{{{ns}}}stdyInfo")
        if ir.descriptive.keywords or ir.descriptive.themes:
            subj = _sub(stdy_info, f"{{{ns}}}subject")
            for kw in ir.descriptive.keywords:
                _sub(subj, f"{{{ns}}}keyword", kw)
            for th in ir.descriptive.themes:
                _sub(subj, f"{{{ns}}}topcClas", th)
        if ir.descriptive.abstract:
            _sub(stdy_info, f"{{{ns}}}abstract", pick_text(ir.descriptive.abstract))

        if ir.coverage.temporal or ir.coverage.spatial_names or ir.coverage.bboxes or ir.coverage.universe:
            sum_dscr = _sub(stdy_info, f"{{{ns}}}sumDscr")
            for t in ir.coverage.temporal:
                if t.start:
                    _sub(sum_dscr, f"{{{ns}}}timePrd", t.start, event="start", date=t.start)
                if t.end:
                    _sub(sum_dscr, f"{{{ns}}}timePrd", t.end, event="end", date=t.end)
            for s in ir.coverage.spatial_names:
                _sub(sum_dscr, f"{{{ns}}}nation", s)
            for b in ir.coverage.bboxes:
                bbox_el = _sub(sum_dscr, f"{{{ns}}}geoBndBox")
                _sub(bbox_el, f"{{{ns}}}westBL", str(b.west))
                _sub(bbox_el, f"{{{ns}}}eastBL", str(b.east))
                _sub(bbox_el, f"{{{ns}}}southBL", str(b.south))
                _sub(bbox_el, f"{{{ns}}}northBL", str(b.north))
            if ir.coverage.universe:
                _sub(sum_dscr, f"{{{ns}}}universe", pick_text(ir.coverage.universe))

        if (
            ir.methodology.sampling
            or ir.methodology.collection_mode
            or ir.methodology.weighting
            or ir.methodology.data_collector
            or ir.methodology.cleaning_operations
        ):
            method = _sub(stdy, f"{{{ns}}}method")
            dc = _sub(method, f"{{{ns}}}dataColl")
            if ir.methodology.data_collector:
                _sub(dc, f"{{{ns}}}dataCollector", ir.methodology.data_collector)
            if ir.methodology.sampling:
                _sub(dc, f"{{{ns}}}sampProc", pick_text(ir.methodology.sampling))
            if ir.methodology.collection_mode:
                _sub(dc, f"{{{ns}}}collMode", pick_text(ir.methodology.collection_mode))
            if ir.methodology.cleaning_operations:
                _sub(dc, f"{{{ns}}}cleanOps", pick_text(ir.methodology.cleaning_operations))
            if ir.methodology.weighting:
                _sub(dc, f"{{{ns}}}weight", pick_text(ir.methodology.weighting))

        if ir.access_and_rights.license or ir.access_and_rights.access_rights:
            da = _sub(stdy, f"{{{ns}}}dataAccs")
            us = _sub(da, f"{{{ns}}}useStmt")
            if ir.access_and_rights.access_rights:
                _sub(us, f"{{{ns}}}restrctn", ir.access_and_rights.access_rights)
            if ir.access_and_rights.license:
                _sub(us, f"{{{ns}}}conditions", ir.access_and_rights.license)

        for f in ir.distributions.files:
            fd = _sub(root, f"{{{ns}}}fileDscr", ID=f.id, **({"URI": f.download_url} if f.download_url else {}))
            ft = _sub(fd, f"{{{ns}}}fileTxt")
            _sub(ft, f"{{{ns}}}fileName", f.name)
            if f.description:
                _sub(ft, f"{{{ns}}}fileCont", pick_text(f.description))

        include_variables = bool(options.get("include_variables", True))
        max_vars = options.get("max_variables")
        vars_to_emit = list(ir.structure.variables) if include_variables else []
        if include_variables and max_vars is not None:
            vars_to_emit = vars_to_emit[: max(0, int(max_vars))]

        if vars_to_emit:
            dd = _sub(root, f"{{{ns}}}dataDscr")
            for v in vars_to_emit:
                v_attrib: dict[str, str] = {"ID": v.id, "name": v.name}
                if v.file_id:
                    v_attrib["files"] = v.file_id
                vel = _sub(dd, f"{{{ns}}}var", **v_attrib)
                if v.label:
                    _sub(vel, f"{{{ns}}}labl", pick_text(v.label))
                if v.question_text:
                    q = _sub(vel, f"{{{ns}}}qstn")
                    _sub(q, f"{{{ns}}}qstnLit", pick_text(v.question_text))
                if v.concept_ref:
                    _sub(vel, f"{{{ns}}}concept", v.concept_label or v.concept_ref, vocabURI=v.concept_ref)
                if v.unit:
                    _sub(vel, f"{{{ns}}}unit", v.unit)
                if v.stats:
                    if v.stats.min_val is not None:
                        _sub(vel, f"{{{ns}}}sumStat", str(v.stats.min_val), type="min")
                    if v.stats.max_val is not None:
                        _sub(vel, f"{{{ns}}}sumStat", str(v.stats.max_val), type="max")
                    if v.stats.mean is not None:
                        _sub(vel, f"{{{ns}}}sumStat", str(v.stats.mean), type="mean")
                    if v.stats.stdev is not None:
                        _sub(vel, f"{{{ns}}}sumStat", str(v.stats.stdev), type="stdev")
                    if v.stats.valid_count is not None:
                        _sub(vel, f"{{{ns}}}sumStat", str(v.stats.valid_count), type="vald")
                    if v.stats.missing_count is not None:
                        _sub(vel, f"{{{ns}}}sumStat", str(v.stats.missing_count), type="invd")
                if v.codelist_id and v.codelist_id in ir.codelists:
                    for c in ir.codelists[v.codelist_id].categories:
                        c_attrib = {"missing": "Y"} if c.is_missing else {}
                        cat = _sub(vel, f"{{{ns}}}catgry", **c_attrib)
                        _sub(cat, f"{{{ns}}}catValu", c.value)
                        if c.label:
                            _sub(cat, f"{{{ns}}}labl", pick_text(c.label))
                        if c.frequency is not None:
                            _sub(cat, f"{{{ns}}}catStat", str(c.frequency), type="freq")
                vfmt = "numeric" if v.data_type in {"integer", "number", "float"} else "character"
                _sub(vel, f"{{{ns}}}varFormat", type=vfmt)

        for r in ir.distributions.external_resources:
            om_attrs: dict[str, str] = {}
            if r.url:
                om_attrs["URI"] = r.url
            if r.resource_type:
                om_attrs["type"] = r.resource_type
            om = _sub(root, f"{{{ns}}}otherMat", **om_attrs)
            _sub(om, f"{{{ns}}}labl", r.title)
            if r.description:
                _sub(om, f"{{{ns}}}txt", r.description)

        ET.indent(root, space="  ")
        xml_str = ET.tostring(root, encoding="unicode", xml_declaration=True)
        if options.get("as_model"):
            from dartfx.ddi.ddicodebook.utils import loadxmlstring

            return loadxmlstring(xml_str)
        return xml_str
