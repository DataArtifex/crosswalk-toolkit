"""Convert canonical DDI-Codebook metadata (or ``codeBookType``) into W3C DCAT / DCAT-US / DCAT-AP / HVD."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from rdflib import Graph, URIRef

from dartfx.dcat import dcat_ap, dcat_ap_hvd, dcat_us
from dartfx.dcat.profiles import DcatProfile, get_profile_classes, resolve_dcat_profile


def _attr(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _coerce_metadata(source: Any) -> Any:
    """Accept a ``CodebookMetadata``-like object, a ``codeBookType`` with ``extract_metadata()``, or a Mapping."""
    if hasattr(source, "extract_metadata") and callable(source.extract_metadata):
        return source.extract_metadata()
    return source


def _infer_iana_media_type(media_type: str | None, file_type: str | None = None) -> URIRef | None:
    mt = (media_type or "").strip()
    if mt and "/" in mt:
        return URIRef(f"http://www.iana.org/assignments/media-types/{mt}")
    ft = (file_type or "").strip().lower()
    if "csv" in ft:
        return URIRef("http://www.iana.org/assignments/media-types/text/csv")
    if "xml" in ft or "ddi" in ft:
        return URIRef("http://www.iana.org/assignments/media-types/application/xml")
    if "json" in ft:
        return URIRef("http://www.iana.org/assignments/media-types/application/json")
    return None


class DdiCodebookDcatConverter:
    """Converter mapping ``CodebookMetadata`` (or ``codeBookType``) to DCAT RDF graphs."""

    def __init__(self, profile: DcatProfile | str = DcatProfile.US):
        self.profile = resolve_dcat_profile(profile)

    def build_dataset(
        self,
        source: Any,
        profile: DcatProfile | str | None = None,
        catalog_uri: str | None = None,
    ) -> tuple[Any, list[Any]]:
        """Build a DCAT Dataset and optional DataService(s) from DDI-Codebook metadata."""
        meta = _coerce_metadata(source)
        active = resolve_dcat_profile(profile) if profile is not None else self.profile
        _cat_cls, dataset_cls, dist_cls, service_cls = get_profile_classes(active)

        ds_id = (
            _attr(meta, "landing_page")
            or _attr(meta, "ddi_url")
            or _attr(meta, "json_url")
            or f"urn:ddi:{_attr(meta, 'id') or 'dataset'}"
        )
        dataset = dataset_cls(id=ds_id)

        title = _attr(meta, "title") or _attr(meta, "id")
        if title:
            dataset.add_title(title)
        if abstract := _attr(meta, "abstract"):
            dataset.add_description(abstract)

        if landing_page := _attr(meta, "landing_page"):
            dataset.add_landing_page(URIRef(landing_page))

        if ds_ident := _attr(meta, "id"):
            dataset.add_identifier(ds_ident)
        if doi := _attr(meta, "doi"):
            dataset.add_identifier(f"https://doi.org/{doi}")

        if mod_date := _attr(meta, "date_modified"):
            dataset.add_modified_date(mod_date)
        if pub_date := _attr(meta, "date_published"):
            dataset.add_release_date(pub_date)

        if lang := _attr(meta, "language"):
            dataset.add_language(lang)

        # Keywords & topics
        seen_kw: set[str] = set()
        for kw_list_name in ("topics", "keywords"):
            for kw in _attr(meta, kw_list_name) or []:
                val = _attr(kw, "value") or (kw if isinstance(kw, str) else None)
                if val and val not in seen_kw:
                    seen_kw.add(val)
                    dataset.add_keyword(val)
        for dom in _attr(meta, "portal_domains") or []:
            if dom and dom not in seen_kw:
                seen_kw.add(dom)
                dataset.add_keyword(dom)

        # License & Access
        if lic_url := _attr(meta, "license_url"):
            dataset.add_license(URIRef(lic_url))
        elif lic := _attr(meta, "license"):
            dataset.add_license(lic)

        access_notes = list(_attr(meta, "access_conditions") or []) + list(_attr(meta, "restrictions") or [])
        access_type = _attr(meta, "data_access_type")
        if access_type and active == DcatProfile.US:
            dataset.add_access_restriction(
                dcat_us.AccessRestriction(
                    id=f"{ds_id}#access",
                    restrictionStatus=access_type,
                )
            )
        elif access_notes:
            dataset.add_access_rights(" ".join(access_notes))
        elif access_type:
            dataset.add_access_rights(access_type)

        # Publishers & Creators
        if cat_uri := (catalog_uri or _attr(meta, "catalog_url")):
            dataset.add_publisher(cat_uri)
        for prod in _attr(meta, "producers") or []:
            if name := _attr(prod, "name"):
                dataset.add_publisher(name)
        for dist in _attr(meta, "distributors") or []:
            if name := _attr(dist, "name"):
                dataset.add_publisher(name)
        if provider_org := _attr(meta, "provider_org"):
            if prov_ror := _attr(provider_org, "ror"):
                dataset.add_publisher(URIRef(f"https://ror.org/{prov_ror}"))
            elif prov_name := _attr(provider_org, "name"):
                dataset.add_publisher(prov_name)
        for auth in _attr(meta, "authors") or []:
            if name := _attr(auth, "name"):
                dataset.add_creator(name)

        # Spatial
        seen_spatial: set[str] = set()
        for nat in _attr(meta, "nations") or []:
            n_name = _attr(nat, "name")
            if n_name and n_name not in seen_spatial:
                seen_spatial.add(n_name)
                dataset.spatial.append(n_name)
        for gc in _attr(meta, "geog_cover") or []:
            if gc and gc not in seen_spatial:
                seen_spatial.add(gc)
                dataset.spatial.append(gc)
        for gn in _attr(meta, "portal_geonames") or []:
            if gn and gn not in seen_spatial:
                seen_spatial.add(gn)
                dataset.spatial.append(URIRef(gn))
        if active == DcatProfile.US:
            for idx, box in enumerate(_attr(meta, "geo_bounding_boxes") or [], start=1):
                w, e, s, n = _attr(box, "west"), _attr(box, "east"), _attr(box, "south"), _attr(box, "north")
                if None not in (w, e, s, n) and hasattr(dcat_us, "GeographicBoundingBox"):
                    dataset.spatial.append(
                        dcat_us.GeographicBoundingBox(
                            id=f"{ds_id}#bbox-{idx}",
                            westBoundingLongitude=w,
                            eastBoundingLongitude=e,
                            southBoundingLatitude=s,
                            northBoundingLatitude=n,
                        )
                    )

        # Distributions: DDI XML, JSON API, and data files with download URLs
        if ddi_url := _attr(meta, "ddi_url"):
            ddi_dist = dist_cls(id=ddi_url)
            ddi_dist.title.append("DDI Codebook XML")
            ddi_dist.add_download_url(URIRef(ddi_url))
            ddi_dist.add_media_type(URIRef("http://www.iana.org/assignments/media-types/application/xml"))
            if active == DcatProfile.AP_HVD:
                ddi_dist.add_access_url(URIRef(ddi_url))
                ddi_dist.make_hvd_compliant()
            dataset.distribution.append(ddi_dist)

        if json_url := _attr(meta, "json_url"):
            json_dist = dist_cls(id=json_url)
            json_dist.title.append("JSON Metadata")
            json_dist.add_download_url(URIRef(json_url))
            json_dist.add_media_type(URIRef("http://www.iana.org/assignments/media-types/application/json"))
            if active == DcatProfile.AP_HVD:
                json_dist.add_access_url(URIRef(json_url))
                json_dist.make_hvd_compliant()
            dataset.distribution.append(json_dist)

        for f in _attr(meta, "files") or []:
            f_url = _attr(f, "download_url")
            if not f_url:
                continue
            f_dist = dist_cls(id=f_url)
            if f_name := _attr(f, "name"):
                f_dist.title.append(f_name)
            f_dist.add_download_url(URIRef(f_url))
            if media_ref := _infer_iana_media_type(_attr(f, "media_type"), _attr(f, "file_type")):
                f_dist.add_media_type(media_ref)
            if active == DcatProfile.AP_HVD:
                f_dist.add_access_url(URIRef(f_url))
                f_dist.make_hvd_compliant()
            dataset.distribution.append(f_dist)

        services: list[Any] = []
        if json_url := _attr(meta, "json_url"):
            svc = service_cls(id=json_url)
            svc.endpointURL.append(URIRef(json_url))
            svc.servesDataset.append(dataset)
            if active == DcatProfile.AP_HVD:
                svc.add_applicable_legislation(dcat_ap_hvd.HVD_REGULATION)
            services.append(svc)

        if active == DcatProfile.AP_HVD:
            dataset.add_applicable_legislation(dcat_ap_hvd.HVD_REGULATION)

        return dataset, services

    def build_graph(
        self,
        sources: list[Any],
        profile: DcatProfile | str | None = None,
        catalog_uri: str | None = None,
        catalog_title: str | None = None,
        catalog_publishers: list[str] | None = None,
        catalog_spatial: list[str] | None = None,
    ) -> Graph:
        """Build a complete DCAT RDF graph containing a Catalog and one or more Datasets."""
        active = resolve_dcat_profile(profile) if profile is not None else self.profile
        catalog_cls, _ds_cls, _dist_cls, _svc_cls = get_profile_classes(active)

        first_meta = _coerce_metadata(sources[0]) if sources else None
        eff_cat_uri = catalog_uri or (_attr(first_meta, "catalog_url") if first_meta else None) or "urn:dcat:catalog"
        catalog = catalog_cls(id=eff_cat_uri)
        eff_cat_title = catalog_title or (_attr(first_meta, "catalog_name") if first_meta else None)
        if eff_cat_title:
            catalog.add_title(eff_cat_title)
        for pub in catalog_publishers or []:
            catalog.add_publisher(pub)
        for sp in catalog_spatial or []:
            catalog.spatial.append(sp)
        if active == DcatProfile.AP_HVD:
            catalog.add_applicable_legislation(dcat_ap_hvd.HVD_REGULATION)

        for src in sources:
            dataset, services = self.build_dataset(src, profile=active, catalog_uri=eff_cat_uri)
            catalog.add_dataset(dataset)
            for svc in services:
                catalog.add_service(svc)

        graph = catalog.to_rdf_graph()
        if active == DcatProfile.US:
            graph.bind("dcat-us", dcat_us.DCAT_US, override=True)
        elif active in (DcatProfile.AP, DcatProfile.AP_HVD):
            graph.bind("dcatap", dcat_ap.DCATAP, override=True)
        return graph


def codebook_to_dcat_graph(
    source: Any,
    profile: DcatProfile | str = DcatProfile.US,
    catalog_uri: str | None = None,
    catalog_title: str | None = None,
) -> Graph:
    """Convert a DDI-Codebook or ``CodebookMetadata`` into a DCAT ``rdflib.Graph``."""
    converter = DdiCodebookDcatConverter(profile=profile)
    return converter.build_graph([source], catalog_uri=catalog_uri, catalog_title=catalog_title)
