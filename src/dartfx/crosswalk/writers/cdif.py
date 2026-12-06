"""CDIF 2.0 writer (discovery, data_description, complete) from FairMetadataIR."""

from __future__ import annotations

from typing import Any

from dartfx.crosswalk.base import SpecWriter
from dartfx.crosswalk.ir.models import FairMetadataIR, allocate_variables_per_file, pick_text


class CdifWriter(SpecWriter):
    """Writes ``FairMetadataIR`` to a CDIF 2.0 Pydantic model (or serialized RDF/JSON-LD)."""

    spec_id = "cdif"
    supported_versions = ("2.0",)
    supported_profiles = ("complete", "discovery", "data_description")

    def write(
        self,
        ir: FairMetadataIR,
        version: str | None = None,
        profile: str | None = None,
        **options: Any,
    ) -> Any:
        """Convert ``ir`` into CDIF 2.0 output (model or serialized string if ``format`` is set)."""
        _ = version
        try:
            from dartfx.cdif.serialization import serialize_cdif
            from dartfx.crosswalk.writers._cdif_builder import DdiCodebookCdifConverter
        except ImportError as err:
            raise ImportError(
                "CDIF writing requires 'dartfx-cdif'. Install with: pip install 'dartfx-crosswalk[cdif]'"
            ) from err

        max_vars = options.get("max_variables")
        sel_vars, _ = allocate_variables_per_file(ir.structure.variables, max_variables=max_vars)

        meta_dict: dict[str, Any] = {
            "id": ir.identification.id,
            "doi": ir.identification.doi,
            "version": ir.identification.version,
            "landing_page": ir.identification.landing_page,
            "title": pick_text(ir.descriptive.title) or ir.identification.id,
            "abstract": pick_text(ir.descriptive.abstract),
            "keywords": ir.descriptive.keywords,
            "topics": ir.descriptive.themes,
            "languages": ir.descriptive.languages,
            "license": ir.access_and_rights.license_name or ir.access_and_rights.license,
            "license_url": ir.access_and_rights.license,
            "access_conditions": pick_text(ir.access_and_rights.access_conditions),
            "citation": pick_text(ir.access_and_rights.citation),
            "date_created": ir.provenance.date_created,
            "date_modified": ir.provenance.date_modified,
            "date_published": ir.provenance.date_published,
            "authors": [{"name": a.name, "orcid": a.orcid, "uri": a.url} for a in ir.agents.creators],
            "distributors": [{"name": a.name, "uri": a.url} for a in ir.agents.publishers],
            "funders": [{"name": a.name, "uri": a.url} for a in ir.agents.funders],
            "temporal_coverages": [
                {"start": t.start, "end": t.end, "text": pick_text(t.description)} for t in ir.coverage.temporal
            ],
            "nations": ir.coverage.spatial_names,
            "geographic_bboxes": [
                {"west": b.west, "east": b.east, "south": b.south, "north": b.north} for b in ir.coverage.bboxes
            ],
            "files": [
                {
                    "id": f.id,
                    "name": f.name,
                    "description": pick_text(f.description),
                    "download_url": f.download_url,
                    "media_type": f.media_type,
                }
                for f in ir.distributions.files
            ],
            "variables": [
                {
                    "id": v.id,
                    "name": v.name,
                    "label": pick_text(v.label),
                    "description": pick_text(v.description),
                    "file_ids": [v.file_id] if v.file_id else [],
                    "data_type": v.data_type,
                    "unit": v.unit,
                    "concept_uri": v.concept_ref,
                    "min_val": v.stats.min_val if v.stats else None,
                    "max_val": v.stats.max_val if v.stats else None,
                    "mean": v.stats.mean if v.stats else None,
                    "stdev": v.stats.stdev if v.stats else None,
                    "categories": [
                        {"value": c.value, "label": pick_text(c.label), "is_missing": c.is_missing}
                        for c in (ir.codelists[v.codelist_id].categories if v.codelist_id in ir.codelists else [])
                    ],
                }
                for v in sel_vars
            ],
        }

        converter = DdiCodebookCdifConverter()
        prof = (profile or "complete").strip().lower()
        if prof == "discovery":
            model = converter.build_discovery(
                meta_dict,
                include_variables=options.get("include_variables", True),
            )
        elif prof in {"data_description", "data-description"}:
            model = converter.build_data_description(
                meta_dict,
                include_stats=options.get("include_stats", True),
                include_codes=options.get("include_codes", False),
                max_codes=options.get("max_codes", 20),
            )
        else:
            model = converter.build_combined(
                meta_dict,
                include_variables=options.get("include_variables", True),
                include_stats=options.get("include_stats", True),
                include_codes=options.get("include_codes", False),
                max_codes=options.get("max_codes", 20),
            )

        if fmt := options.get("format"):
            return serialize_cdif(model, flavor=str(fmt))
        return model
