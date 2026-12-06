"""FAIR Data JSON Schema (fairschema) reader -> FairMetadataIR."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from dartfx.crosswalk.base import SpecReader
from dartfx.crosswalk.ir.models import (
    AccessAndRightsFacet,
    Agent,
    AgentsFacet,
    BoundingBox,
    Checksum,
    CodeCategory,
    CodeList,
    CoverageFacet,
    DatasetRelation,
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
    pick_text,
)


def _prop_dtype(prop: dict[str, Any]) -> Any:
    raw_type = prop.get("type")
    if isinstance(raw_type, list):
        non_null = [t for t in raw_type if t != "null"]
        raw_type = non_null[0] if non_null else "string"
    fmt = prop.get("format")
    if fmt == "date":
        return "date"
    if fmt == "date-time":
        return "datetime"
    if raw_type in {"integer", "number", "string", "boolean", "array", "object"}:
        return raw_type
    return "string"


class FairSchemaReader(SpecReader):
    """Reads a FAIR Data JSON Schema (``.fair.json``, dict, or ``DatasetSchema``) into ``FairMetadataIR``."""

    spec_id = "fairschema"
    supported_versions = ("1.0",)

    def read(self, source: Any, **options: Any) -> FairMetadataIR:
        """Parse a FAIRSchema input into ``FairMetadataIR``."""
        _ = options
        raw: dict[str, Any]
        if isinstance(source, Path):
            raw = json.loads(source.read_text(encoding="utf-8"))
        elif isinstance(source, str):
            stripped = source.strip()
            if stripped.startswith("{"):
                raw = json.loads(stripped)
            else:
                raw = json.loads(Path(stripped).read_text(encoding="utf-8"))
        elif isinstance(source, dict):
            raw = source
        elif hasattr(source, "model_dump"):
            raw = source.model_dump(by_alias=True, exclude_none=True)
        else:
            raise TypeError(f"Unsupported FAIRSchema source type: {type(source).__name__}")

        ds_id = str(raw.get("$id") or raw.get("title") or "dataset")
        identifiers: list[Identifier] = []
        doi: str | None = None
        urn: str | None = None
        for item in raw.get("fair:identifiers") or []:
            if isinstance(item, dict):
                val = str(item.get("value") or item.get("id") or "")
                scheme = item.get("scheme")
            else:
                val = str(item)
                scheme = None
            if not val:
                continue
            is_doi = (scheme or "").lower() == "doi" or val.startswith("10.")
            if is_doi and not doi:
                doi = val
            if (scheme or "").lower() == "urn" and not urn:
                urn = val
            identifiers.append(Identifier(value=val, scheme=scheme, is_doi=is_doi))

        landing_page: str | None = None
        files: list[DistributionFile] = []
        ext_resources: list[ExternalResource] = []
        for idx, lnk in enumerate(raw.get("links") or []):
            if not isinstance(lnk, dict):
                continue
            href = lnk.get("href")
            rel = str(lnk.get("rel") or "")
            if rel in {"about", "canonical", "alternate"} and not landing_page and href:
                landing_page = str(href)
            elif rel == "enclosure" and href:
                chk_raw = lnk.get("fair:checksum")
                chk = (
                    Checksum(algorithm=str(chk_raw.get("algorithm") or "SHA256"), value=str(chk_raw.get("value")))
                    if isinstance(chk_raw, dict) and chk_raw.get("value")
                    else None
                )
                files.append(
                    DistributionFile(
                        id=f"F{idx + 1}",
                        name=pick_text(lnk.get("title")) or Path(str(href)).name or f"file_{idx + 1}",
                        description=lnk.get("description"),
                        download_url=str(href),
                        media_type=lnk.get("targetMediaType"),
                        byte_size=lnk.get("fair:byteSize"),
                        checksum=chk,
                        compress_format=lnk.get("fair:compressFormat"),
                    )
                )
            elif href:
                ext_resources.append(
                    ExternalResource(
                        title=pick_text(lnk.get("title")) or rel or str(href),
                        resource_type=rel or None,
                        url=str(href),
                        media_type=lnk.get("targetMediaType"),
                    )
                )

        def _parse_agents(val: Any, default_role: str) -> list[Agent]:
            items = val if isinstance(val, list) else ([val] if val else [])
            out: list[Agent] = []
            for it in items:
                if isinstance(it, str):
                    out.append(Agent(name=it, role=default_role))
                elif isinstance(it, dict) and it.get("name"):
                    out.append(
                        Agent(
                            name=str(it["name"]),
                            role=it.get("role") or default_role,
                            affiliation=it.get("affiliation"),
                            orcid=it.get("orcid"),
                            ror=it.get("ror"),
                            email=it.get("email"),
                            url=it.get("url"),
                        )
                    )
            return out

        temporal: list[TemporalRange] = []
        tc = raw.get("fair:temporalCoverage")
        if isinstance(tc, dict):
            temporal.append(TemporalRange(start=tc.get("start"), end=tc.get("end"), description=tc.get("description")))
        elif isinstance(tc, list):
            for item in tc:
                if isinstance(item, dict):
                    temporal.append(
                        TemporalRange(start=item.get("start"), end=item.get("end"), description=item.get("description"))
                    )

        spatial_names: list[str] = []
        bboxes: list[BoundingBox] = []
        sc = raw.get("fair:spatialCoverage")
        if isinstance(sc, dict):
            if sc.get("name"):
                spatial_names.append(str(sc["name"]))
            if isinstance(sc.get("bbox"), list) and len(sc["bbox"]) == 4:
                w, s, e, n = sc["bbox"]
                bboxes.append(BoundingBox(west=float(w), south=float(s), east=float(e), north=float(n)))
        elif isinstance(sc, str):
            spatial_names.extend([p.strip() for p in sc.split(",") if p.strip()])
        raw_bbox = raw.get("fair:spatialBoundingBox")
        if isinstance(raw_bbox, list) and len(raw_bbox) == 4 and not bboxes:
            w, s, e, n = raw_bbox
            bboxes.append(BoundingBox(west=float(w), south=float(s), east=float(e), north=float(n)))

        defs: dict[str, Any] = raw.get("$defs") if isinstance(raw.get("$defs"), dict) else {}

        def _resolve_prop(prop: dict[str, Any]) -> dict[str, Any]:
            merged: dict[str, Any] = {}
            ref = prop.get("$ref")
            if isinstance(ref, str) and ref.startswith("#/$defs/"):
                target = defs.get(ref.removeprefix("#/$defs/"))
                if isinstance(target, dict):
                    merged.update(target)
            if isinstance(prop.get("allOf"), list):
                for sub in prop["allOf"]:
                    if isinstance(sub, dict):
                        sref = sub.get("$ref")
                        if isinstance(sref, str) and sref.startswith("#/$defs/"):
                            target = defs.get(sref.removeprefix("#/$defs/"))
                            if isinstance(target, dict):
                                merged.update(target)
                        else:
                            merged.update(sub)
            merged.update(prop)
            return merged

        props: dict[str, Any] = raw.get("properties") or {}
        required_set = set(raw.get("required") or [])
        variables: list[VariableField] = []
        codelists: dict[str, CodeList] = {}

        for v_name, raw_p in props.items():
            if not isinstance(raw_p, dict):
                continue
            p = _resolve_prop(raw_p)
            cl_id: str | None = None
            cats: list[CodeCategory] = []
            missing_vals = {str(m) for m in (p.get("fair:missingValues") or [])}
            if isinstance(p.get("oneOf"), list):
                for entry in p["oneOf"]:
                    if isinstance(entry, dict) and "const" in entry:
                        val_str = str(entry["const"])
                        cats.append(
                            CodeCategory(
                                value=val_str,
                                label=entry.get("title") or entry.get("description"),
                                is_missing=val_str in missing_vals,
                            )
                        )
            elif isinstance(p.get("enum"), list):
                for val in p["enum"]:
                    val_str = str(val)
                    cats.append(CodeCategory(value=val_str, is_missing=val_str in missing_vals))
            if cats:
                cl_id = f"cl_{v_name}"
                codelists[cl_id] = CodeList(id=cl_id, name=pick_text(p.get("fair:label")) or v_name, categories=cats)

            raw_stats = p.get("fair:statistics")
            v_stats = None
            if isinstance(raw_stats, dict):
                v_stats = VariableStats(
                    min_val=raw_stats.get("min"),
                    max_val=raw_stats.get("max"),
                    mean=raw_stats.get("mean"),
                    stdev=raw_stats.get("stddev") or raw_stats.get("stdev"),
                    valid_count=raw_stats.get("validCount"),
                    missing_count=raw_stats.get("missingCount"),
                )

            v_constraints = None
            if any(k in p for k in ("pattern", "minLength", "maxLength", "minimum", "maximum", "enum")):
                v_constraints = FieldConstraints(
                    pattern=p.get("pattern"),
                    min_length=p.get("minLength"),
                    max_length=p.get("maxLength"),
                    minimum=p.get("minimum"),
                    maximum=p.get("maximum"),
                    enum=p.get("enum"),
                )

            raw_type = p.get("type")
            nullable = True
            if v_name in required_set:
                nullable = False
            elif isinstance(raw_type, list) and "null" not in raw_type:
                nullable = False

            variables.append(
                VariableField(
                    id=v_name,
                    name=v_name,
                    label=p.get("fair:label") or p.get("title"),
                    description=p.get("fair:description") or p.get("description"),
                    file_id=files[0].id if files else "F1",
                    data_type=_prop_dtype(p),
                    format=p.get("format"),
                    measurement_level=p.get("fair:measurementLevel"),
                    unit=p.get("fair:measurementUnit"),
                    concept_ref=p.get("fair:conceptRef"),
                    concept_label=pick_text(p.get("fair:concept")),
                    is_array=raw_type == "array",
                    nullable=nullable,
                    codelist_id=cl_id,
                    stats=v_stats,
                    constraints=v_constraints,
                    question_text=p.get("fair:questionText"),
                )
            )

        relations = [
            DatasetRelation(
                relation_type=str(r.get("relationType") or "foreignKey"),
                target_table=str(r.get("targetRef") or ""),
                source_fields=list(r.get("sourceVariables") or []),
                target_fields=list(r.get("targetVariables") or []),
                cardinality=r.get("cardinality"),
                description=r.get("description"),
            )
            for r in (raw.get("fair:datasetRelations") or [])
            if isinstance(r, dict) and r.get("targetRef")
        ]

        tables = [
            TableStructure(
                id=files[0].id if files else "F1",
                name=files[0].name if files else (pick_text(raw.get("title")) or ds_id),
                file_id=files[0].id if files else "F1",
            )
        ]

        lic_val = raw.get("fair:license")
        lic_str = lic_val.get("url") or lic_val.get("name") if isinstance(lic_val, dict) else lic_val

        return FairMetadataIR(
            identification=IdentificationFacet(
                id=ds_id,
                doi=doi,
                urn=urn,
                identifiers=identifiers,
                version=pick_text(raw.get("fair:version")),
                landing_page=landing_page,
            ),
            descriptive=DescriptiveFacet(
                title=raw.get("fair:label") or raw.get("title") or ds_id,
                abstract=raw.get("fair:description") or raw.get("description"),
                keywords=list(raw.get("fair:keywords") or []),
                themes=[str(t) for t in ([raw.get("fair:conceptRef")] if raw.get("fair:conceptRef") else [])],
                languages=list(raw.get("fair:languages") or []),
            ),
            agents=AgentsFacet(
                creators=_parse_agents(raw.get("fair:creators"), "creator"),
                publishers=_parse_agents(raw.get("fair:publisher"), "publisher"),
                funders=_parse_agents(raw.get("fair:funders"), "funder"),
                contact_points=_parse_agents(raw.get("fair:contactPoint"), "contact"),
            ),
            coverage=CoverageFacet(
                temporal=temporal,
                spatial_names=spatial_names,
                bboxes=bboxes,
                universe=raw.get("fair:universe"),
            ),
            access_and_rights=AccessAndRightsFacet(
                license=str(lic_str) if lic_str else None,
                access_rights=pick_text(raw.get("fair:accessRights")),
                citation=raw.get("fair:citation"),
            ),
            distributions=DistributionsFacet(files=files, external_resources=ext_resources),
            structure=StructureFacet(tables=tables, variables=variables, relations=relations),
            codelists=codelists,
            methodology=MethodologyFacet(
                sampling=raw.get("fair:sampling"),
                collection_mode=raw.get("fair:collectionMode"),
                weighting=raw.get("fair:weighting"),
            ),
            provenance=ProvenanceFacet(
                source_spec="fairschema",
                source_version="1.0",
                date_created=raw.get("fair:dateCreated"),
                date_modified=raw.get("fair:dateModified"),
            ),
        )
