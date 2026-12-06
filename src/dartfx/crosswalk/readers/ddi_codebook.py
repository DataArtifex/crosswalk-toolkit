"""DDI-Codebook reader (1.2.2, 2.5, 2.6) -> FairMetadataIR."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from dartfx.crosswalk.base import SpecReader
from dartfx.crosswalk.ir.models import (
    AccessAndRightsFacet,
    Agent,
    AgentsFacet,
    BoundingBox,
    CodeCategory,
    CodeList,
    CoverageFacet,
    DescriptiveFacet,
    DistributionFile,
    DistributionsFacet,
    ExternalResource,
    FairMetadataIR,
    FieldConstraints,
    IdentificationFacet,
    Identifier,
    MethodologyFacet,
    ProvenanceFacet,
    StructureFacet,
    TableStructure,
    TemporalRange,
    VariableField,
    VariableStats,
)


def _map_var_dtype(raw: str | None) -> Any:
    mapping = {
        "integer": "integer",
        "int": "integer",
        "number": "number",
        "numeric": "number",
        "float": "float",
        "decimal": "float",
        "boolean": "boolean",
        "bool": "boolean",
        "date": "date",
        "datetime": "datetime",
    }
    if not raw:
        return "string"
    return mapping.get(raw.strip().lower(), "string")


def _map_measurement_level(raw: str | None) -> Any:
    if not raw:
        return None
    low = raw.strip().lower()
    if low in {"nominal", "ordinal", "interval", "ratio", "continuous", "discrete"}:
        return low
    return None


def _first_str(items: list[str] | None) -> str | None:
    if not items:
        return None
    return "; ".join(items)


class DdiCodebookReader(SpecReader):
    """Reads DDI-Codebook XML (1.2.2 / 2.5 / 2.6), file paths, or ``codeBookType`` into ``FairMetadataIR``."""

    spec_id = "ddi-c"
    supported_versions = ("2.6", "2.5", "1.2.2")

    def detect_version(self, source: Any) -> str | None:
        """Detect DDI-Codebook version from XML attributes/namespaces or ``codeBookType``."""
        if hasattr(source, "version") and source.version:
            return str(source.version)
        xml_text: str | None = None
        if isinstance(source, Path):
            xml_text = source.read_text(encoding="utf-8")
        elif isinstance(source, str):
            stripped = source.strip()
            if stripped.startswith("<"):
                xml_text = stripped
            elif Path(stripped).exists():
                xml_text = Path(stripped).read_text(encoding="utf-8")
        if xml_text:
            try:
                root = ET.fromstring(xml_text)
                ver = root.attrib.get("version")
                if ver:
                    return ver
                if "1_2_2" in root.tag or "1.2" in root.tag:
                    return "1.2.2"
                if "2_5" in root.tag or "2.5" in root.tag:
                    return "2.5"
                if "2_6" in root.tag or "2.6" in root.tag:
                    return "2.6"
            except ET.ParseError:
                pass
        return "2.6"

    def read(self, source: Any, **options: Any) -> FairMetadataIR:
        """Parse DDI-Codebook input into ``FairMetadataIR``."""
        _ = options
        try:
            from dartfx.ddi.ddicodebook.extract import extract_codebook_metadata
            from dartfx.ddi.ddicodebook.model import codeBookType
            from dartfx.ddi.ddicodebook.utils import loadxml, loadxmlstring
        except ImportError as err:
            raise ImportError(
                "DDI-Codebook support requires 'dartfx-ddi'. Install with: pip install 'dartfx-crosswalk[ddi]'"
            ) from err

        detected_ver = self.detect_version(source) or "2.6"
        cb: codeBookType
        if isinstance(source, codeBookType):
            cb = source
        elif isinstance(source, Path):
            cb = loadxml(str(source))
        elif isinstance(source, str):
            stripped = source.strip()
            cb = loadxmlstring(stripped) if stripped.startswith("<") else loadxml(stripped)
        else:
            raise TypeError(f"Unsupported DDI-Codebook source type: {type(source).__name__}")

        meta = extract_codebook_metadata(cb)
        raw_vars_by_id = {v.id: v for v in cb.search_variables() if getattr(v, "id", None)}

        identifiers = [Identifier(value=i.value, scheme=i.agency, is_doi=i.is_doi) for i in meta.identifiers if i.value]

        creators = [
            Agent(
                name=a.name,
                agent_type="organization" if a.affiliation else "unknown",
                role=a.role,
                affiliation=a.affiliation,
                ror=a.ror,
                email=a.email,
                url=a.uri,
            )
            for a in meta.authors
            if a.name
        ]
        publishers = [
            Agent(name=p.name, agent_type="organization", role=p.role or "publisher", ror=p.ror, url=p.uri)
            for p in (list(meta.distributors) + list(meta.producers))
            if p.name
        ]
        funders = [
            Agent(name=f.agency, agent_type="organization", role=f.role or "funder") for f in meta.funders if f.agency
        ]
        contacts = [
            Agent(name=c.name, role=c.role or "contact", email=c.email, url=c.uri) for c in meta.contacts if c.name
        ]

        temporal = [
            TemporalRange(start=t.start, end=t.end, description=t.label)
            for t in meta.temporal_coverage
            if t.start or t.end or t.label
        ]
        bboxes = [BoundingBox(west=b.west, east=b.east, south=b.south, north=b.north) for b in meta.geo_bounding_boxes]

        files = [
            DistributionFile(
                id=f.id,
                name=f.name or f.id,
                description=f.description,
                download_url=f.download_url,
                media_type=f.media_type,
                row_count=f.case_count,
                var_count=f.variable_count,
            )
            for f in meta.files
        ]
        tables = [TableStructure(id=f.id, name=f.name, description=f.description, file_id=f.id) for f in files]
        ext_resources = [
            ExternalResource(
                title=r.title,
                resource_type=r.resource_type,
                url=r.url,
                media_type=r.media_type,
                description=r.description,
            )
            for r in meta.external_resources
            if r.title
        ]
        if not ext_resources:
            for om in getattr(cb, "otherMat", None) or []:
                labl_items = getattr(om, "labl", None) or []
                om_title = None
                if labl_items:
                    first_l = labl_items[0] if isinstance(labl_items, list) else labl_items
                    om_title = getattr(first_l, "content", None) or getattr(first_l, "value", None)
                om_uri = getattr(om, "URI", None) or getattr(om, "uri", None)
                om_type = getattr(om, "type", None) or getattr(om, "type_", None)
                txt_items = getattr(om, "txt", None) or []
                om_desc = None
                if txt_items:
                    first_t = txt_items[0] if isinstance(txt_items, list) else txt_items
                    om_desc = getattr(first_t, "content", None) or getattr(first_t, "value", None)
                if om_title or om_uri:
                    ext_resources.append(
                        ExternalResource(
                            title=str(om_title or om_uri),
                            resource_type=str(om_type) if om_type else None,
                            url=str(om_uri) if om_uri else None,
                            description=str(om_desc) if om_desc else None,
                        )
                    )

        codelists: dict[str, CodeList] = {}
        variables: list[VariableField] = []
        for v in meta.variables:
            cl_id: str | None = None
            if v.categories:
                cl_id = f"cl_{v.id}"
                codelists[cl_id] = CodeList(
                    id=cl_id,
                    name=v.label or v.name,
                    categories=[
                        CodeCategory(
                            value=str(c.value),
                            label=c.label,
                            is_missing=bool(c.is_missing),
                            frequency=int(c.frequency) if c.frequency is not None else None,
                        )
                        for c in v.categories
                    ],
                )

            ss = v.summary_stats or {}
            min_v = ss.get("min")
            max_v = ss.get("max")
            mean_v = ss.get("mean")
            stdev_v = ss.get("stdev")
            valid_v = ss.get("vald") or ss.get("valid")
            missing_v = ss.get("invd") or ss.get("missing")

            v_stats = None
            if any(x is not None for x in (min_v, max_v, mean_v, stdev_v, valid_v, missing_v)):
                v_stats = VariableStats(
                    min_val=min_v,
                    max_val=max_v,
                    mean=float(mean_v) if mean_v is not None else None,
                    stdev=float(stdev_v) if stdev_v is not None else None,
                    valid_count=int(valid_v) if valid_v is not None else None,
                    missing_count=int(missing_v) if missing_v is not None else None,
                )
            v_constraints = None
            if min_v is not None or max_v is not None:
                v_constraints = FieldConstraints(minimum=min_v, maximum=max_v)

            concept_ref: str | None = None
            concept_label: str | None = None
            unit_val: str | None = None
            raw_v = raw_vars_by_id.get(v.id)
            if raw_v is not None:
                if getattr(raw_v, "concept", None):
                    c0 = raw_v.concept[0]
                    concept_ref = (
                        getattr(c0, "vocabUri", None)
                        or getattr(c0, "vocabInstanceURI", None)
                        or getattr(c0, "vocabURI", None)
                    )
                    concept_label = getattr(c0, "content", None)
                if getattr(raw_v, "unit", None):
                    unit_val = str(raw_v.unit[0])

            variables.append(
                VariableField(
                    id=v.id,
                    name=v.name,
                    label=v.label,
                    description=v.description,
                    file_id=v.file_ids[0] if v.file_ids else (files[0].id if files else None),
                    data_type=_map_var_dtype(v.data_type),
                    measurement_level=_map_measurement_level(v.interval),
                    unit=unit_val,
                    concept_ref=concept_ref,
                    concept_label=concept_label,
                    codelist_id=cl_id,
                    stats=v_stats,
                    constraints=v_constraints,
                    question_text=v.question_text,
                )
            )

        alt_titles = [meta.alternate_title] if meta.alternate_title else []
        raw_access_cond = _first_str(meta.access_conditions)
        inferred_license = meta.license_url or meta.license
        if not inferred_license and raw_access_cond and raw_access_cond.startswith(("http://", "https://")):
            inferred_license = raw_access_cond

        cleaning_ops = _first_str(getattr(meta, "cleaning_operations", None))
        if not cleaning_ops:
            for sd in getattr(cb, "stdyDscr", None) or []:
                for meth in getattr(sd, "method", None) or []:
                    for dc in getattr(meth, "dataColl", None) or []:
                        for co in getattr(dc, "cleanOps", None) or []:
                            txt = getattr(co, "content", None) or getattr(co, "value", None)
                            if txt and str(txt).strip():
                                cleaning_ops = str(txt).strip()
                                break
                        if cleaning_ops:
                            break
                    if cleaning_ops:
                        break
                if cleaning_ops:
                    break

        return FairMetadataIR(
            identification=IdentificationFacet(
                id=meta.id or "dataset",
                doi=meta.doi,
                identifiers=identifiers,
                version=meta.version,
                landing_page=meta.landing_page,
            ),
            descriptive=DescriptiveFacet(
                title=meta.title,
                alt_titles=alt_titles,
                abstract=meta.abstract,
                keywords=[k.value for k in meta.keywords if k.value],
                themes=[t.value for t in meta.topics if t.value],
                languages=[meta.language] if meta.language else [],
            ),
            agents=AgentsFacet(
                creators=creators,
                publishers=publishers,
                funders=funders,
                contact_points=contacts,
            ),
            coverage=CoverageFacet(
                temporal=temporal,
                spatial_names=[n.name for n in meta.nations if n.name] + list(meta.geog_cover),
                spatial_codes=[n.abbr for n in meta.nations if n.abbr],
                bboxes=bboxes,
                universe=_first_str(meta.universe),
                unit_of_analysis=_first_str(meta.analysis_units),
            ),
            access_and_rights=AccessAndRightsFacet(
                license=inferred_license,
                license_name=meta.license,
                access_rights=_first_str(meta.restrictions) or meta.data_access_type,
                access_conditions=raw_access_cond,
                citation=meta.citation,
            ),
            distributions=DistributionsFacet(files=files, external_resources=ext_resources),
            structure=StructureFacet(tables=tables, variables=variables),
            codelists=codelists,
            methodology=MethodologyFacet(
                sampling=_first_str(meta.sampling_procedure),
                collection_mode=_first_str(meta.collection_mode),
                weighting=_first_str(meta.weighting),
                data_collector=meta.data_collectors[0].name if meta.data_collectors else None,
                cleaning_operations=cleaning_ops,
            ),
            provenance=ProvenanceFacet(
                source_spec="ddi-c",
                source_version=detected_ver,
                date_created=meta.date_created,
                date_modified=meta.date_modified,
                date_published=meta.date_published,
            ),
        )
