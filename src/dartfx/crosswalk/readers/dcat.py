"""W3C DCAT-3 RDF reader -> FairMetadataIR."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from dartfx.crosswalk.base import SpecReader
from dartfx.crosswalk.ir.models import (
    AccessAndRightsFacet,
    Agent,
    AgentsFacet,
    CoverageFacet,
    DescriptiveFacet,
    DistributionFile,
    DistributionsFacet,
    ExternalResource,
    FairMetadataIR,
    IdentificationFacet,
    ProvenanceFacet,
    TemporalRange,
)


class DcatReader(SpecReader):
    """Reads a DCAT-3 ``rdflib.Graph`` or RDF file (TTL/JSON-LD/XML) into ``FairMetadataIR``."""

    spec_id = "dcat"
    supported_versions = ("3.0",)

    def read(self, source: Any, **options: Any) -> FairMetadataIR:
        """Parse DCAT RDF into ``FairMetadataIR``.

        Supports ``dataset_uri`` option to select a specific ``dcat:Dataset`` in a multi-dataset catalog.
        """
        dataset_uri = options.get("dataset_uri")
        try:
            from rdflib import DCAT, DCTERMS, FOAF, RDF, Graph, URIRef
            from rdflib.namespace import Namespace

            VCARD = Namespace("http://www.w3.org/2006/vcard/ns#")
        except ImportError as err:
            raise ImportError(
                "DCAT reading requires 'rdflib' / 'dartfx-dcat'. Install with: pip install 'dartfx-crosswalk[dcat]'"
            ) from err

        if isinstance(source, Graph):
            graph = source
        elif isinstance(source, Path):
            graph = Graph()
            fmt = "json-ld" if source.suffix.lower() in {".jsonld", ".json"} else "turtle"
            graph.parse(str(source), format=fmt)
        elif isinstance(source, str):
            graph = Graph()
            stripped = source.strip()
            if stripped.startswith("{"):
                graph.parse(data=stripped, format="json-ld")
            elif Path(stripped).exists():
                p = Path(stripped)
                fmt = "json-ld" if p.suffix.lower() in {".jsonld", ".json"} else "turtle"
                graph.parse(str(p), format=fmt)
            else:
                graph.parse(data=stripped, format="turtle")
        else:
            raise TypeError(f"Unsupported DCAT source type: {type(source).__name__}")

        if dataset_uri:
            target_uri = URIRef(str(dataset_uri))
            ds_uri = target_uri if (target_uri, RDF.type, DCAT.Dataset) in graph else None
            if ds_uri is None:
                raise ValueError(f"Dataset URI '{dataset_uri}' not found in DCAT graph.")
        else:
            ds_uri = next(graph.subjects(RDF.type, DCAT.Dataset), None)
            if ds_uri is None:
                raise ValueError("No dcat:Dataset resource found in DCAT graph.")

        ds_id = str(ds_uri)
        title = next((str(o) for o in graph.objects(ds_uri, DCTERMS.title)), ds_id)
        abstract = next((str(o) for o in graph.objects(ds_uri, DCTERMS.description)), None)
        landing = next((str(o) for o in graph.objects(ds_uri, DCAT.landingPage)), None)
        version = next((str(o) for o in graph.objects(ds_uri, DCAT.version)), None)
        keywords = [str(o) for o in graph.objects(ds_uri, DCAT.keyword)]
        themes = [str(o) for o in graph.objects(ds_uri, DCAT.theme)]
        languages = [str(o) for o in graph.objects(ds_uri, DCTERMS.language)]

        creators = [
            Agent(name=next((str(n) for n in graph.objects(c, FOAF.name)), str(c)), role="creator")
            for c in graph.objects(ds_uri, DCTERMS.creator)
        ]
        publishers = [
            Agent(name=next((str(n) for n in graph.objects(p, FOAF.name)), str(p)), role="publisher")
            for p in graph.objects(ds_uri, DCTERMS.publisher)
            if (p, RDF.type, DCAT.Catalog) not in graph
        ]
        contact_points: list[Agent] = []
        for cp in graph.objects(ds_uri, DCAT.contactPoint):
            cp_name = (
                next((str(o) for o in graph.objects(cp, VCARD.fn)), None)
                or next((str(o) for o in graph.objects(cp, FOAF.name)), None)
                or str(cp)
            )
            cp_email = next((str(o) for o in graph.objects(cp, VCARD.hasEmail)), None) or next(
                (str(o) for o in graph.objects(cp, FOAF.mbox)), None
            )
            if cp_email and cp_email.startswith("mailto:"):
                cp_email = cp_email.removeprefix("mailto:")
            contact_points.append(Agent(name=cp_name, email=cp_email, role="contact"))

        lic = next((str(o) for o in graph.objects(ds_uri, DCTERMS.license)), None)
        access_rights = next((str(o) for o in graph.objects(ds_uri, DCTERMS.accessRights)), None)
        citation = next((str(o) for o in graph.objects(ds_uri, DCTERMS.bibliographicCitation)), None)
        dcatap_leg = [str(o) for o in graph.objects(ds_uri, URIRef("http://data.europa.eu/r5r/applicableLegislation"))]
        hvd_cats = [str(o) for o in graph.objects(ds_uri, URIRef("http://data.europa.eu/r5r/hvdCategory"))]

        temporal: list[TemporalRange] = []
        for t in graph.objects(ds_uri, DCTERMS.temporal):
            start = next((str(o) for o in graph.objects(t, DCAT.startDate)), None)
            end = next((str(o) for o in graph.objects(t, DCAT.endDate)), None)
            if start or end:
                temporal.append(TemporalRange(start=start, end=end))

        spatial = [str(o) for o in graph.objects(ds_uri, DCTERMS.spatial)]

        files: list[DistributionFile] = []
        for idx, dist in enumerate(graph.objects(ds_uri, DCAT.distribution)):
            d_title = next((str(o) for o in graph.objects(dist, DCTERMS.title)), f"dist_{idx + 1}")
            dl = next((str(o) for o in graph.objects(dist, DCAT.downloadURL)), None)
            acc = next((str(o) for o in graph.objects(dist, DCAT.accessURL)), None)
            mt = next((str(o) for o in graph.objects(dist, DCAT.mediaType)), None)
            if mt and mt.startswith("http://www.iana.org/assignments/media-types/"):
                mt = mt.removeprefix("http://www.iana.org/assignments/media-types/")
            files.append(
                DistributionFile(
                    id=f"F{idx + 1}",
                    name=d_title,
                    download_url=dl,
                    access_url=acc,
                    media_type=mt,
                )
            )

        external_resources = [
            ExternalResource(
                title=next((str(t) for t in graph.objects(p, DCTERMS.title)), str(p)),
                url=str(p),
            )
            for p in graph.objects(ds_uri, FOAF.page)
        ]

        return FairMetadataIR(
            identification=IdentificationFacet(id=ds_id, version=version, landing_page=landing),
            descriptive=DescriptiveFacet(
                title=title,
                abstract=abstract,
                keywords=keywords,
                themes=themes,
                languages=languages,
            ),
            agents=AgentsFacet(creators=creators, publishers=publishers, contact_points=contact_points),
            coverage=CoverageFacet(temporal=temporal, spatial_names=spatial),
            access_and_rights=AccessAndRightsFacet(
                license=lic,
                access_rights=access_rights,
                citation=citation,
                applicable_legislation=dcatap_leg,
                hvd_categories=hvd_cats,
            ),
            distributions=DistributionsFacet(files=files, external_resources=external_resources),
            provenance=ProvenanceFacet(
                source_spec="dcat",
                source_version="3.0",
                date_created=next((str(o) for o in graph.objects(ds_uri, DCTERMS.issued)), None),
                date_modified=next((str(o) for o in graph.objects(ds_uri, DCTERMS.modified)), None),
            ),
        )
