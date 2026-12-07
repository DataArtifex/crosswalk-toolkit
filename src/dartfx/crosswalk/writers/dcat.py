"""DCAT-3 writer (W3C, DCAT-US 3.0, DCAT-AP 3.0.1, DCAT-AP HVD) from FairMetadataIR."""

from __future__ import annotations

from typing import Any

from dartfx.crosswalk.base import SpecWriter
from dartfx.crosswalk.ir.models import FairMetadataIR, pick_text


class DcatWriter(SpecWriter):
    """Writes ``FairMetadataIR`` to a DCAT-3 ``rdflib.Graph``."""

    spec_id = "dcat"
    supported_versions = ("3.0",)
    supported_profiles = ("us", "w3c", "ap", "ap-hvd")

    def write(
        self,
        ir: FairMetadataIR,
        version: str | None = None,
        profile: str | None = None,
        **options: Any,
    ) -> Any:
        """Convert ``ir`` into an ``rdflib.Graph`` for the requested DCAT profile."""
        _ = version
        try:
            from dartfx.crosswalk.writers._dcat_builder import DdiCodebookDcatConverter
        except ImportError as err:
            raise ImportError(
                "DCAT writing requires 'dartfx-dcat'. Install with: pip install 'dartfx-crosswalk[dcat]'"
            ) from err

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
            "access_authority": ir.access_and_rights.access_rights,
            "access_conditions": pick_text(ir.access_and_rights.access_conditions),
            "citation": pick_text(ir.access_and_rights.citation),
            "date_created": ir.provenance.date_created,
            "date_modified": ir.provenance.date_modified,
            "date_published": ir.provenance.date_published,
            "authors": [{"name": a.name, "orcid": a.orcid, "uri": a.url} for a in ir.agents.creators],
            "distributors": [{"name": a.name, "uri": a.url} for a in ir.agents.publishers],
            "contacts": [{"name": a.name, "email": a.email, "uri": a.url} for a in ir.agents.contact_points],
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
            "other_materials": [
                {"title": r.title, "uri": r.url, "resource_type": r.resource_type, "description": r.description}
                for r in ir.distributions.external_resources
            ],
        }

        effective_profile = profile or "ap-hvd"
        converter = DdiCodebookDcatConverter(profile=effective_profile)
        graph = converter.build_graph(
            [meta_dict],
            catalog_uri=options.get("catalog_uri"),
            catalog_title=options.get("catalog_title"),
        )

        # Attach citation, contact points, external docs, & HVD fields directly on the Dataset node
        from rdflib import DCAT, DCTERMS, FOAF, RDF, BNode, Literal, Namespace, URIRef

        vcard = Namespace("http://www.w3.org/2006/vcard/ns#")
        ds_uri = next(graph.subjects(RDF.type, DCAT.Dataset), None)
        if ds_uri is not None:
            cit_str = pick_text(ir.access_and_rights.citation)
            if cit_str and not any(graph.objects(ds_uri, DCTERMS.bibliographicCitation)):
                graph.add((ds_uri, DCTERMS.bibliographicCitation, Literal(cit_str)))

            if ir.agents.contact_points and not any(graph.objects(ds_uri, DCAT.contactPoint)):
                for cp in ir.agents.contact_points:
                    cp_node = BNode()
                    graph.add((ds_uri, DCAT.contactPoint, cp_node))
                    graph.add((cp_node, RDF.type, vcard.Kind))
                    if cp.name:
                        graph.add((cp_node, vcard.fn, Literal(cp.name)))
                    if cp.email:
                        email_uri = cp.email if cp.email.startswith("mailto:") else f"mailto:{cp.email}"
                        graph.add((cp_node, vcard.hasEmail, URIRef(email_uri)))

            if ir.distributions.external_resources and not any(graph.objects(ds_uri, FOAF.page)):
                for res in ir.distributions.external_resources:
                    if res.url:
                        graph.add((ds_uri, FOAF.page, URIRef(res.url)))

            if effective_profile.lower() in {"ap", "ap-hvd"} and (
                ir.access_and_rights.applicable_legislation or ir.access_and_rights.hvd_categories
            ):

                def _uri_or_literal(val: str) -> URIRef | Literal:
                    cleaned = val.strip()
                    if cleaned.startswith(("http://", "https://", "urn:")):
                        return URIRef(cleaned)
                    return Literal(cleaned)

                for leg in ir.access_and_rights.applicable_legislation:
                    graph.add((ds_uri, URIRef("http://data.europa.eu/r5r/applicableLegislation"), _uri_or_literal(leg)))
                for cat in ir.access_and_rights.hvd_categories:
                    graph.add((ds_uri, URIRef("http://data.europa.eu/r5r/hvdCategory"), _uri_or_literal(cat)))

        return graph
