"""DDI-Lifecycle (3.3 & 4.0) reader converting XML or model objects into FairMetadataIR."""

from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from dartfx.crosswalk.base import SpecReader
from dartfx.crosswalk.ir.models import (
    AccessAndRightsFacet,
    Agent,
    AgentsFacet,
    CodeCategory,
    CodeList,
    CoverageFacet,
    DescriptiveFacet,
    DistributionFile,
    DistributionsFacet,
    FairMetadataIR,
    I18nText,
    IdentificationFacet,
    Identifier,
    MethodologyFacet,
    ProvenanceFacet,
    StructureFacet,
    TableStructure,
    TemporalRange,
    VariableField,
    pick_text,
)


def _extract_i18n(val: Any) -> I18nText | None:
    """Extract an I18nText (str or {lang: text}) from DDI-L LangString / InternationalString / list."""
    if val is None:
        return None
    if isinstance(val, str):
        cleaned = val.strip()
        return cleaned or None

    # Single LangString
    if hasattr(val, "value") and hasattr(val, "language"):
        v = str(getattr(val, "value", "") or "").strip()
        return v or None

    # List of LangString or objects with string/content/multilingual_string_value
    if isinstance(val, list):
        lang_map: dict[str, str] = {}
        plain: list[str] = []
        for item in val:
            if isinstance(item, str):
                if item.strip():
                    plain.append(item.strip())
            elif hasattr(item, "value") and hasattr(item, "language"):
                v = str(getattr(item, "value", "") or "").strip()
                lang = str(getattr(item, "language", "") or "en").strip() or "en"
                if v:
                    lang_map[lang] = v
            else:
                nested = _extract_i18n(
                    getattr(item, "string", None)
                    or getattr(item, "content", None)
                    or getattr(item, "multilingual_string_value", None)
                    or getattr(item, "string_value", None)
                )
                if isinstance(nested, dict):
                    lang_map.update(nested)
                elif isinstance(nested, str):
                    plain.append(nested)
        if len(lang_map) > 1:
            return lang_map
        if len(lang_map) == 1:
            return next(iter(lang_map.values()))
        return plain[0] if plain else None

    # Object wrapping string / content / literal_text / name
    for attr in (
        "string",
        "content",
        "multilingual_string_value",
        "string_value",
        "literal_text",
        "text_content",
        "name",
    ):
        sub = getattr(val, attr, None)
        if sub is not None:
            res = _extract_i18n(sub)
            if res is not None:
                return res
    return None


def _as_list(val: Any) -> list[Any]:
    """Normalize a single value, list, or None into a list."""
    if val is None:
        return []
    if isinstance(val, list):
        return val
    return [val]


def _extract_date_str(val: Any) -> str | None:
    """Extract an ISO or historical date string from a DDI-L date value."""
    if val is None:
        return None
    if hasattr(val, "to_xml_text"):
        txt = str(val.to_xml_text() or "").strip()
        return txt or None
    if hasattr(val, "non_iso_date") and getattr(val, "non_iso_date", None):
        txt = str(val.non_iso_date).strip()
        return txt or None
    txt = str(val).strip()
    return txt or None


_EMAIL_SUFFIX_RE = re.compile(r"^(.*?)\s*\(([^()\s@]+@[^()\s@]+)\)\s*$")


def _ref_key(obj: Any) -> str | None:
    urn = getattr(obj, "urn", None)
    if urn:
        return str(urn)
    oid = getattr(obj, "id", None)
    if oid:
        return str(oid)
    return None


def _map_ddil_dtype(rep: Any) -> tuple[str, str | None]:
    """Infer IR data_type and measurement_level from a DDI-L VariableRepresentation."""
    if rep is None:
        return "string", None
    val_rep = getattr(rep, "value_representation", None) or rep
    cls_name = type(val_rep).__name__.lower()

    data_type = "string"
    if "numeric" in cls_name:
        num_type = str(getattr(val_rep, "numeric_type_code", "") or "").lower()
        data_type = "integer" if "int" in num_type else "float"
    elif "datetime" in cls_name:
        data_type = "datetime"
    elif "code" in cls_name or "category" in cls_name:
        data_type = "string"

    scale: str | None = None
    cl_code = getattr(val_rep, "classification_level_code", None) or getattr(val_rep, "classification_level", None)
    cl_str = (pick_text(_extract_i18n(cl_code)) or "").lower()
    if cl_str in {"nominal", "ordinal", "interval", "ratio", "continuous", "discrete"}:
        scale = cl_str
    return data_type, scale


class DdiLifecycleReader(SpecReader):
    """Reads DDI-Lifecycle (3.3 or 4.0) XML or ``ddilifecycle`` model objects into ``FairMetadataIR``."""

    spec_id = "ddi-l"
    supported_versions = ("4.0", "3.3")

    def read(self, source: Any, **options: Any) -> FairMetadataIR:
        """Parse DDI-L 3.3/4.0 XML, file path, or model object(s) into ``FairMetadataIR``."""
        _ = options
        try:
            from dartfx.ddi import ddilifecycle
            from dartfx.ddi.ddilifecycle.model_4_0_rc1 import CogsValue
        except ImportError as err:
            raise ImportError(
                "DDI-Lifecycle reading requires 'dartfx-ddi'. Install with: pip install 'dartfx-crosswalk[ddi]'"
            ) from err

        detected_version = "4.0"
        fragments: list[Any] = []
        raw_xml_bytes: bytes | None = None

        if isinstance(source, CogsValue):
            if "model_3_3" in type(source).__module__:
                detected_version = "3.3"
            fragments = [source]
        elif isinstance(source, (list, tuple)) and source and all(isinstance(x, CogsValue) for x in source):
            if any("model_3_3" in type(x).__module__ for x in source):
                detected_version = "3.3"
            fragments = list(source)
        elif isinstance(source, Path):
            raw_xml_bytes = source.read_bytes()
            head = raw_xml_bytes[:4096].decode("utf-8", errors="ignore")
            if "ddi:instance:3_3" in head or "ddi:reusable:3_3" in head:
                detected_version = "3.3"
            fragments = self._stream_bytes(ddilifecycle, raw_xml_bytes, detected_version)
        elif isinstance(source, str):
            stripped = source.strip()
            if stripped.startswith("<"):
                raw_xml_bytes = stripped.encode("utf-8")
                head = stripped[:4096]
                if "ddi:instance:3_3" in head or "ddi:reusable:3_3" in head:
                    detected_version = "3.3"
                fragments = self._stream_bytes(ddilifecycle, raw_xml_bytes, detected_version)
            else:
                p = Path(stripped)
                raw_xml_bytes = p.read_bytes()
                head = raw_xml_bytes[:4096].decode("utf-8", errors="ignore")
                if "ddi:instance:3_3" in head or "ddi:reusable:3_3" in head:
                    detected_version = "3.3"
                fragments = self._stream_bytes(ddilifecycle, raw_xml_bytes, detected_version)
        else:
            raise TypeError(f"Unsupported DDI-Lifecycle source type: {type(source).__name__}")

        if not fragments:
            raise ValueError("No DDI-Lifecycle fragments could be parsed from source.")

        return self._build_ir(fragments, detected_version, raw_xml_bytes=raw_xml_bytes)

    def _stream_bytes(self, ddilifecycle: Any, raw_bytes: bytes, version: str) -> list[Any]:
        target_types = (
            "StudyUnit",
            "PhysicalInstance",
            "Variable",
            "CodeList",
            "Category",
            "Concept",
            "Universe",
            "QuestionItem",
            "Organization",
            "Individual",
            "SamplingProcedure",
            "Weighting",
        )
        frags = list(
            ddilifecycle.stream_ddil(
                io.BytesIO(raw_bytes),
                resource_types=target_types,
                model_version=version,
            )
        )
        if not frags and version == "3.3":
            try:
                frags = [ddilifecycle.from_ddi33_xml(raw_bytes, target_model="3.3")]
            except Exception:
                pass
        return frags

    def _build_ir(
        self,
        fragments: list[Any],
        version: str,
        *,
        raw_xml_bytes: bytes | None = None,
    ) -> FairMetadataIR:
        study_unit: Any = None
        physical_instances: list[Any] = []
        raw_vars: list[Any] = []
        raw_codelists: list[Any] = []
        categories_by_key: dict[str, Any] = {}
        concepts_by_key: dict[str, Any] = {}
        universes_by_key: dict[str, Any] = {}
        questions_by_key: dict[str, Any] = {}
        sampling_texts: list[str] = []
        weighting_texts: list[str] = []
        agents: list[Agent] = []

        expanded_fragments: list[Any] = []
        for frag in fragments:
            tname = getattr(frag, "_cogs_type", type(frag).__name__)
            if tname == "DDIInstance":
                expanded_fragments.extend(_as_list(getattr(frag, "study_unit_reference", None)))
                expanded_fragments.extend(_as_list(getattr(frag, "resource_package_reference", None)))
            else:
                expanded_fragments.append(frag)

        for frag in expanded_fragments:
            tname = getattr(frag, "_cogs_type", type(frag).__name__)
            key = _ref_key(frag)
            if tname in ("StudyUnit", "ResourcePackage") and study_unit is None:
                study_unit = frag
            elif tname == "PhysicalInstance":
                physical_instances.append(frag)
            elif tname == "Variable":
                raw_vars.append(frag)
            elif tname == "CodeList":
                raw_codelists.append(frag)
            elif tname == "Category" and key:
                categories_by_key[key] = frag
                if getattr(frag, "id", None):
                    categories_by_key[str(frag.id)] = frag
            elif tname == "Concept" and key:
                concepts_by_key[key] = frag
                if getattr(frag, "id", None):
                    concepts_by_key[str(frag.id)] = frag
            elif tname == "Universe" and key:
                universes_by_key[key] = frag
                if getattr(frag, "id", None):
                    universes_by_key[str(frag.id)] = frag
            elif tname == "QuestionItem" and key:
                questions_by_key[key] = frag
                if getattr(frag, "id", None):
                    questions_by_key[str(frag.id)] = frag
            elif tname == "SamplingProcedure":
                txt = pick_text(_extract_i18n(getattr(frag, "description", None)))
                if txt:
                    sampling_texts.append(txt)
            elif tname == "Weighting":
                txt = pick_text(_extract_i18n(getattr(frag, "description", None)))
                if txt:
                    weighting_texts.append(txt)
            elif tname in {"Organization", "Individual"}:
                name_val = pick_text(
                    _extract_i18n(
                        getattr(frag, "organization_name", None)
                        or getattr(frag, "individual_name", None)
                        or getattr(frag, "label", None)
                    )
                )
                if name_val:
                    agents.append(
                        Agent(
                            name=name_val,
                            agent_type="person" if tname == "Individual" else "organization",
                        )
                    )

        # Identification & Descriptive from StudyUnit (or first fragment)
        primary = study_unit or fragments[0]
        ds_id = str(getattr(primary, "id", None) or "ddil_dataset")
        ds_urn = str(getattr(primary, "urn", None)) if getattr(primary, "urn", None) else None
        ds_ver = str(getattr(primary, "version", None)) if getattr(primary, "version", None) else None

        title: I18nText | None = None
        abstract: I18nText | None = None
        keywords: list[str] = []
        themes: list[str] = []
        creators: list[Agent] = []
        publishers: list[Agent] = []
        contributors: list[Agent] = []
        contact_points: list[Agent] = []
        doi: str | None = None
        identifiers: list[Identifier] = []
        date_published: str | None = None
        temporal: list[TemporalRange] = []
        spatial_names: list[str] = []
        universe_text: I18nText | None = None
        license_val: str | None = None
        collection_modes: list[str] = []
        data_collectors: list[str] = []

        if study_unit is not None:
            cit = getattr(study_unit, "citation", None)
            if cit is not None:
                title = _extract_i18n(getattr(cit, "title", None))
                for cr in _as_list(getattr(cit, "creator", None)):
                    cname = pick_text(_extract_i18n(getattr(cr, "creator_name", None) or cr))
                    if cname:
                        creators.append(Agent(name=cname, role="creator"))
                for pub in _as_list(getattr(cit, "publisher", None)):
                    pname = pick_text(_extract_i18n(getattr(pub, "publisher_name", None) or pub))
                    if pname:
                        publishers.append(Agent(name=pname, agent_type="organization", role="publisher"))
                for ct in _as_list(getattr(cit, "contributor", None)):
                    ct_name = pick_text(_extract_i18n(getattr(ct, "contributor_name", None) or ct))
                    if not ct_name:
                        continue
                    ct_role = pick_text(_extract_i18n(getattr(ct, "contributor_role", None)))
                    role_lower = (ct_role or "").lower()
                    if role_lower == "contact":
                        m_email = _EMAIL_SUFFIX_RE.match(ct_name)
                        if m_email:
                            contact_points.append(
                                Agent(
                                    name=m_email.group(1).strip() or m_email.group(2),
                                    email=m_email.group(2),
                                    role="contact",
                                )
                            )
                        else:
                            contact_points.append(Agent(name=ct_name, role="contact"))
                    else:
                        contributors.append(Agent(name=ct_name, role=ct_role or "contributor"))
                for ii in _as_list(getattr(cit, "international_identifier", None)):
                    id_val = str(getattr(ii, "identifier_content", None) or "").strip()
                    if not id_val:
                        continue
                    agency_val = pick_text(_extract_i18n(getattr(ii, "managing_agency", None)))
                    is_doi = (agency_val or "").lower() == "doi" or id_val.lower().startswith("doi:")
                    if is_doi and doi is None:
                        doi = id_val
                    identifiers.append(Identifier(value=id_val, scheme=agency_val, is_doi=is_doi))
                pub_dt = getattr(cit, "publication_date", None)
                if pub_dt is not None:
                    date_published = _extract_date_str(
                        getattr(pub_dt, "simple_date", None)
                        or getattr(pub_dt, "start_date", None)
                        or getattr(pub_dt, "historical_date", None)
                    )
                dc_rights = getattr(cit, "dublin_core_rights", None) or getattr(cit, "copyright", None)
                if dc_rights:
                    license_val = pick_text(_extract_i18n(dc_rights))
            abstract = _extract_i18n(getattr(study_unit, "abstract", None))
            cov = getattr(study_unit, "coverage", None)
            if cov is not None:
                top_cov = getattr(cov, "topical_coverage", None)
                if top_cov is not None:
                    for kw in _as_list(getattr(top_cov, "keyword", None)):
                        ktxt = pick_text(_extract_i18n(kw))
                        if ktxt:
                            keywords.append(ktxt)
                    for subj in _as_list(getattr(top_cov, "subject", None)):
                        stxt = pick_text(_extract_i18n(subj))
                        if stxt:
                            themes.append(stxt)
                for tc in _as_list(getattr(cov, "temporal_coverage", None)):
                    for rd in _as_list(getattr(tc, "reference_date", None)):
                        s_dt = _extract_date_str(
                            getattr(rd, "start_date", None)
                            or getattr(rd, "simple_date", None)
                            or getattr(rd, "historical_start_date", None)
                            or getattr(rd, "historical_date", None)
                        )
                        e_dt = _extract_date_str(
                            getattr(rd, "end_date", None)
                            or getattr(rd, "simple_date", None)
                            or getattr(rd, "historical_end_date", None)
                            or getattr(rd, "historical_date", None)
                        )
                        if s_dt or e_dt:
                            temporal.append(TemporalRange(start=s_dt, end=e_dt))
                for sc in _as_list(getattr(cov, "spatial_coverage", None)):
                    for desc_item in _as_list(getattr(sc, "description", None)):
                        desc = pick_text(_extract_i18n(desc_item))
                        if desc and desc not in spatial_names:
                            spatial_names.append(desc)
            u_ref = getattr(study_unit, "universe_reference", None)
            if u_ref is not None and universe_text is None:
                universe_text = _extract_i18n(getattr(u_ref, "description", None) or getattr(u_ref, "label", None))
            for dc in _as_list(getattr(study_unit, "data_collection_reference", None)):
                meth = getattr(dc, "methodology_reference", None)
                if meth is not None:
                    for sp in _as_list(getattr(meth, "sampling_procedure", None)):
                        sp_txt = pick_text(_extract_i18n(getattr(sp, "description", None) or sp))
                        if sp_txt:
                            sampling_texts.append(sp_txt)
                for ce in _as_list(getattr(dc, "collection_event", None)):
                    for moc in _as_list(getattr(ce, "mode_of_collection", None)):
                        moc_txt = pick_text(_extract_i18n(getattr(moc, "description", None) or moc))
                        if moc_txt:
                            collection_modes.append(moc_txt)
                    for org in _as_list(getattr(ce, "data_collector_organization_reference", None)):
                        org_ident = getattr(org, "organization_identification", None)
                        org_names = getattr(org_ident, "organization_name", None) if org_ident is not None else None
                        org_txt = pick_text(
                            _extract_i18n(
                                org_names or getattr(org, "organization_name", None) or getattr(org, "label", None)
                            )
                        )
                        if org_txt:
                            data_collectors.append(org_txt)
                for pes in _as_list(getattr(dc, "processing_event_scheme_reference", None)):
                    for pe in _as_list(getattr(pes, "processing_event_reference", None)):
                        for wt in _as_list(getattr(pe, "weighting_reference", None)):
                            wt_txt = pick_text(_extract_i18n(getattr(wt, "description", None) or wt))
                            if wt_txt:
                                weighting_texts.append(wt_txt)

        if study_unit is None and raw_xml_bytes is not None:
            # Resilient fallback if StudyUnit had non-strict 3.3 elements skipped by stream_ddil
            try:
                root = ET.fromstring(raw_xml_bytes)
                for el in root.iter():
                    if el.tag.rsplit("}", 1)[-1] == "StudyUnit":
                        for child in el.iter():
                            loc = child.tag.rsplit("}", 1)[-1]
                            txt = (child.text or "").strip()
                            if not txt:
                                continue
                            if loc == "ID" and ds_id == str(getattr(primary, "id", None) or "ddil_dataset"):
                                ds_id = txt
                            elif loc == "Title" and not title:
                                title = txt
                            elif loc == "String" and not title:
                                # Check if nested under Citation/Title
                                pass
                            elif loc == "Abstract" and not abstract:
                                abstract = txt
                        # Look specifically for Citation/Title/String and Abstract/Content
                        for cit_el in el:
                            cloc = cit_el.tag.rsplit("}", 1)[-1]
                            if cloc == "Citation":
                                for sub in cit_el.iter():
                                    sloc = sub.tag.rsplit("}", 1)[-1]
                                    if sloc == "Title":
                                        t_str = "".join(sub.itertext()).strip()
                                        if t_str:
                                            title = t_str
                                            break
                            elif cloc == "Abstract" and not abstract:
                                a_str = "".join(cit_el.itertext()).strip()
                                if a_str:
                                    abstract = a_str
                        break
            except Exception:
                pass

        if not title:
            title = _extract_i18n(getattr(primary, "label", None)) or ds_id
        if not creators and agents:
            creators = agents
        if universes_by_key:
            first_u = next(iter(universes_by_key.values()))
            universe_text = _extract_i18n(getattr(first_u, "description", None) or getattr(first_u, "label", None))

        # Build CodeLists
        codelists: dict[str, CodeList] = {}
        codelist_id_by_ref: dict[str, str] = {}
        for cl in raw_codelists:
            cl_id = str(getattr(cl, "id", None) or f"cl_{len(codelists) + 1}")
            cl_name = pick_text(_extract_i18n(getattr(cl, "label", None) or getattr(cl, "code_list_name", None)))
            cats: list[CodeCategory] = []
            for code in getattr(cl, "code", None) or []:
                cval = pick_text(_extract_i18n(getattr(code, "value", None)))
                if cval is None:
                    continue
                clab: I18nText | None = None
                cat_ref = getattr(code, "category_reference", None)
                if cat_ref is not None:
                    ck = _ref_key(cat_ref)
                    cat_obj = categories_by_key.get(ck or "")
                    if cat_obj is not None:
                        clab = _extract_i18n(getattr(cat_obj, "label", None) or getattr(cat_obj, "category_name", None))
                cats.append(
                    CodeCategory(
                        value=cval,
                        label=clab,
                        is_missing=bool(getattr(code, "is_missing", False)),
                    )
                )
            if cats:
                codelists[cl_id] = CodeList(id=cl_id, name=cl_name or cl_id, categories=cats)
                if getattr(cl, "urn", None):
                    codelist_id_by_ref[str(cl.urn)] = cl_id
                codelist_id_by_ref[cl_id] = cl_id

        # Distributions / Files from PhysicalInstance
        files: list[DistributionFile] = []
        for idx, pi in enumerate(physical_instances):
            fid = str(getattr(pi, "id", None) or f"F{idx + 1}")
            fname = f"{fid}.csv"
            for dfi in getattr(pi, "data_file_identification", None) or []:
                uri = getattr(dfi, "data_file_uri", None)
                if uri:
                    fname = str(uri).rsplit("/", 1)[-1] or fname
                    break
            files.append(DistributionFile(id=fid, name=fname, media_type="text/csv"))

        if not files and raw_vars:
            files.append(DistributionFile(id="F1", name=f"{ds_id}.csv", media_type="text/csv"))
        tables = [TableStructure(id=f.id, name=f.name, file_id=f.id) for f in files]

        # Build Variables
        variables: list[VariableField] = []
        default_fid = files[0].id if files else None
        for idx, v in enumerate(raw_vars):
            vid = str(getattr(v, "id", None) or f"V{idx + 1}")
            vname = pick_text(_extract_i18n(getattr(v, "variable_name", None))) or vid
            vlabel = _extract_i18n(getattr(v, "label", None))
            vdesc = _extract_i18n(getattr(v, "description", None))
            vrep = getattr(v, "variable_representation", None)
            dtype, scale = _map_ddil_dtype(vrep)

            # Linked codelist
            cl_id_linked: str | None = None
            val_rep = getattr(vrep, "value_representation", None) if vrep is not None else None
            if val_rep is not None:
                cl_ref = getattr(val_rep, "code_list_reference", None)
                if cl_ref is not None:
                    ck = _ref_key(cl_ref)
                    if ck and ck in codelist_id_by_ref:
                        cl_id_linked = codelist_id_by_ref[ck]

            # Linked concept
            concept_ref_uri: str | None = None
            c_refs = getattr(v, "concept_reference", None) or []
            if isinstance(c_refs, list) and c_refs:
                concept_ref_uri = _ref_key(c_refs[0])
            elif c_refs:
                concept_ref_uri = _ref_key(c_refs)

            # Linked question
            q_text: I18nText | None = None
            q_intent: I18nText | None = None
            q_refs = getattr(v, "question_reference", None) or []
            first_q_ref = q_refs[0] if isinstance(q_refs, list) and q_refs else (q_refs or None)
            if first_q_ref is not None:
                q_obj = questions_by_key.get(_ref_key(first_q_ref) or "")
                if q_obj is not None:
                    q_text = _extract_i18n(getattr(q_obj, "question_text", None))
                    q_intent = _extract_i18n(getattr(q_obj, "intent", None))

            variables.append(
                VariableField(
                    id=vid,
                    name=vname,
                    label=vlabel,
                    description=vdesc,
                    file_id=default_fid,
                    data_type=dtype,  # type: ignore[arg-type]
                    measurement_level=scale,  # type: ignore[arg-type]
                    concept_ref=concept_ref_uri,
                    is_weight=bool(getattr(v, "is_weight", False)),
                    codelist_id=cl_id_linked,
                    question_text=q_text,
                    question_intent=q_intent,
                )
            )

        return FairMetadataIR(
            identification=IdentificationFacet(
                id=ds_id,
                doi=doi,
                urn=ds_urn,
                identifiers=identifiers,
                version=ds_ver,
            ),
            descriptive=DescriptiveFacet(
                title=title,
                abstract=abstract,
                keywords=keywords,
                themes=themes,
            ),
            agents=AgentsFacet(
                creators=creators,
                publishers=publishers,
                contributors=contributors,
                contact_points=contact_points,
            ),
            coverage=CoverageFacet(
                temporal=temporal,
                spatial_names=spatial_names,
                universe=universe_text,
            ),
            access_and_rights=AccessAndRightsFacet(license=license_val),
            distributions=DistributionsFacet(files=files),
            structure=StructureFacet(tables=tables, variables=variables),
            codelists=codelists,
            methodology=MethodologyFacet(
                sampling=sampling_texts[0] if sampling_texts else None,
                collection_mode=collection_modes[0] if collection_modes else None,
                weighting=weighting_texts[0] if weighting_texts else None,
                data_collector=data_collectors[0] if data_collectors else None,
            ),
            provenance=ProvenanceFacet(
                source_spec="ddi-l",
                source_version=version,
                date_published=date_published,
            ),
        )
