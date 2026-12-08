"""FAIR Data JSON Schema (fairschema) writer from FairMetadataIR."""

from __future__ import annotations

from typing import Any

from dartfx.crosswalk.base import SpecWriter
from dartfx.crosswalk.ir.models import FairMetadataIR, pick_text


class FairSchemaWriter(SpecWriter):
    """Writes ``FairMetadataIR`` to a FAIR Data JSON Schema ``DatasetSchema`` (or dict)."""

    spec_id = "fairschema"
    supported_versions = ("1.0",)

    def write(
        self,
        ir: FairMetadataIR,
        version: str | None = None,
        profile: str | None = None,
        **options: Any,
    ) -> Any:
        """Convert ``ir`` into ``dartfx.fairschema.models.DatasetSchema`` (or dict if ``as_dict=True``)."""
        _ = (version, profile)
        try:
            from dartfx.fairschema.models import DatasetSchema
        except ImportError as err:
            raise ImportError(
                "FAIRSchema writing requires 'dartfx-fairschema'. "
                "Install with: pip install 'dartfx-crosswalk[fairschema]'"
            ) from err

        file_id: str | None = options.get("file_id")
        include_variables = bool(options.get("include_variables", True))
        max_vars = options.get("max_variables")
        if include_variables:
            variables = [v for v in ir.structure.variables if file_id is None or v.file_id == file_id]
            if max_vars is not None:
                variables = variables[: max(0, int(max_vars))]
        else:
            variables = []

        properties: dict[str, Any] = {}
        required: list[str] = []

        for v in variables:
            json_type = "number" if v.data_type == "float" else v.data_type
            if json_type in {"date", "datetime"}:
                prop: dict[str, Any] = {"type": ["string", "null"] if v.nullable else "string", "format": json_type}
            else:
                prop = {"type": [json_type, "null"] if v.nullable else json_type}
            if v.format and "format" not in prop:
                prop["format"] = v.format

            if v.label is not None:
                prop["fair:label"] = v.label
            if v.description is not None:
                prop["fair:description"] = v.description
            if v.concept_ref:
                prop["fair:conceptRef"] = v.concept_ref
            if v.concept_label:
                prop["fair:concept"] = v.concept_label
            if v.unit:
                prop["fair:measurementUnit"] = v.unit
            if v.measurement_level:
                prop["fair:measurementLevel"] = v.measurement_level
            if v.question_text is not None:
                prop["fair:questionText"] = v.question_text

            if v.stats is not None:
                stats_dict: dict[str, Any] = {}
                if v.stats.min_val is not None:
                    stats_dict["min"] = v.stats.min_val
                if v.stats.max_val is not None:
                    stats_dict["max"] = v.stats.max_val
                if v.stats.mean is not None:
                    stats_dict["mean"] = v.stats.mean
                if v.stats.stdev is not None:
                    stats_dict["stddev"] = v.stats.stdev
                if v.stats.valid_count is not None:
                    stats_dict["validCount"] = v.stats.valid_count
                if v.stats.missing_count is not None:
                    stats_dict["missingCount"] = v.stats.missing_count
                if stats_dict:
                    prop["fair:statistics"] = stats_dict

            if v.constraints is not None:
                if v.constraints.pattern:
                    prop["pattern"] = v.constraints.pattern
                if v.constraints.min_length is not None:
                    prop["minLength"] = v.constraints.min_length
                if v.constraints.max_length is not None:
                    prop["maxLength"] = v.constraints.max_length
                if v.constraints.minimum is not None:
                    prop["minimum"] = v.constraints.minimum
                if v.constraints.maximum is not None:
                    prop["maximum"] = v.constraints.maximum

            if v.codelist_id and v.codelist_id in ir.codelists:
                cats = ir.codelists[v.codelist_id].categories
                if cats:
                    prop["oneOf"] = [{"const": c.value, "title": pick_text(c.label) or c.value} for c in cats]
                    missing = [c.value for c in cats if c.is_missing]
                    if missing:
                        prop["fair:missingValues"] = missing

            key = v.name
            if key in properties:
                key = f"{v.file_id}_{v.name}" if v.file_id else f"{v.name}_{len(properties)}"
            properties[key] = prop
            if not v.nullable:
                required.append(key)

        links: list[dict[str, Any]] = []
        if ir.identification.landing_page:
            links.append({"href": ir.identification.landing_page, "rel": "about"})
        for f in ir.distributions.files:
            if f.download_url:
                entry: dict[str, Any] = {"href": f.download_url, "rel": "enclosure", "title": f.name}
                if f.media_type:
                    entry["targetMediaType"] = f.media_type
                if f.byte_size is not None:
                    entry["fair:byteSize"] = f.byte_size
                if f.checksum is not None:
                    entry["fair:checksum"] = {"algorithm": f.checksum.algorithm, "value": f.checksum.value}
                links.append(entry)

        payload: dict[str, Any] = {
            "$schema": "https://highvaluedata.net/fair-data-schema",
            "$id": ir.identification.id,
            "type": "object",
            "title": pick_text(ir.descriptive.title) or ir.identification.id,
            "description": pick_text(ir.descriptive.abstract),
            "fair:resourceType": "Dataset",
            "fair:label": ir.descriptive.title,
            "fair:description": ir.descriptive.abstract,
            "fair:version": ir.identification.version,
            "fair:keywords": ir.descriptive.keywords or None,
            "fair:languages": ir.descriptive.languages or None,
            "fair:license": ir.access_and_rights.license,
            "fair:accessRights": ir.access_and_rights.access_rights,
            "fair:citation": ir.access_and_rights.citation,
            "fair:universe": ir.coverage.universe,
            "fair:sampling": ir.methodology.sampling,
            "fair:collectionMode": ir.methodology.collection_mode,
            "fair:weighting": ir.methodology.weighting,
            "fair:dateCreated": ir.provenance.date_created,
            "fair:dateModified": ir.provenance.date_modified,
            "links": links or None,
            "properties": properties,
            "required": required or None,
        }
        if ir.identification.identifiers or ir.identification.doi:
            ids = [{"value": i.value, "scheme": i.scheme} for i in ir.identification.identifiers]
            if ir.identification.doi and not any(i["value"] == ir.identification.doi for i in ids):
                ids.insert(0, {"value": ir.identification.doi, "scheme": "doi"})
            payload["fair:identifiers"] = ids
        if ir.agents.creators:
            payload["fair:creators"] = [
                {"name": a.name, "orcid": a.orcid, "ror": a.ror, "affiliation": a.affiliation}
                for a in ir.agents.creators
            ]
        if ir.agents.publishers:
            payload["fair:publisher"] = [{"name": a.name, "url": a.url} for a in ir.agents.publishers]
        if ir.coverage.temporal:
            payload["fair:temporalCoverage"] = {
                "start": ir.coverage.temporal[0].start,
                "end": ir.coverage.temporal[0].end,
                "description": ir.coverage.temporal[0].description,
            }
        if ir.coverage.spatial_names:
            payload["fair:spatialCoverage"] = ", ".join(ir.coverage.spatial_names)
        if ir.coverage.bboxes:
            b = ir.coverage.bboxes[0]
            payload["fair:spatialBoundingBox"] = [b.west, b.south, b.east, b.north]
        if ir.structure.relations:
            payload["fair:datasetRelations"] = [
                {
                    "relationType": r.relation_type,
                    "targetRef": r.target_table,
                    "sourceVariables": r.source_fields,
                    "targetVariables": r.target_fields,
                    "cardinality": r.cardinality,
                }
                for r in ir.structure.relations
            ]

        clean_payload = {k: v for k, v in payload.items() if v is not None}
        if options.get("as_dict"):
            return clean_payload
        return DatasetSchema.model_validate(clean_payload)
