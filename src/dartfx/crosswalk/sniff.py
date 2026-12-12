"""Heuristic specification sniffer for auto-detecting incoming metadata formats."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from dartfx.crosswalk.spec import SpecRef

_CODEBOOK_VERSION_RE = re.compile(r"<(?:[A-Za-z0-9_.-]+:)?codeBook\b[^>]*\bversion\s*=\s*['\"]([^'\"]+)['\"]", re.I)


def _sniff_xml(text: str) -> SpecRef | None:
    head = text[:8192]
    if re.search(r"<(?:[A-Za-z0-9_.-]+:)?codeBook\b", head):
        ver = "2.6"
        m = _CODEBOOK_VERSION_RE.search(head)
        if m:
            raw_v = m.group(1).strip()
            if raw_v.startswith("1.2"):
                ver = "1.2.2"
            elif raw_v.startswith("2.6"):
                ver = "2.6"
            elif raw_v.startswith("2.5"):
                ver = "2.5"
        elif "ddi:codebook:2_5" in head:
            ver = "2.5"
        elif "ddi:codebook:2_6" in head:
            ver = "2.6"
        elif "1_2_2" in head:
            ver = "1.2.2"
        return SpecRef(spec="ddi-c", version=ver)

    if "https://ddialliance.org/ddi" in head or "ddi:instance:4" in head:
        return SpecRef(spec="ddi-l", version="4.0")

    if (
        "ddi:instance:3_3" in head
        or "ddi:reusable:3_3" in head
        or re.search(r"<(?:[A-Za-z0-9_.-]+:)?(?:DDIInstance|FragmentInstance)\b", head)
    ):
        return SpecRef(spec="ddi-l", version="3.3")

    if "<rdf:RDF" in head or "http://www.w3.org/1999/02/22-rdf-syntax-ns#" in head:
        return _sniff_rdf_text(text)

    return None


def _sniff_rdf_text(text: str) -> SpecRef | None:
    if "http://www.w3.org/ns/dcat#" in text or "dcat:Dataset" in text:
        if "hvdCategory" in text or "reg_impl/2023/138" in text:
            return SpecRef(spec="dcat", version="3.0", profile="ap-hvd")
        return SpecRef(spec="dcat", version="3.0")

    if "ddialliance.org/Specification/DDI-CDI" in text:
        return SpecRef(spec="ddi-cdi", version="1.0")

    if "cdif.org" in text:
        return SpecRef(spec="cdif", version="2.0")

    return None


def _flatten_strings(obj: Any) -> list[str]:
    out: list[str] = []
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, list):
        for item in obj:
            out.extend(_flatten_strings(item))
    elif isinstance(obj, dict):
        for val in obj.values():
            out.extend(_flatten_strings(val))
    return out


def _sniff_json_dict(data: dict[str, Any]) -> SpecRef | None:
    # 1. FAIR Data JSON Schema
    schema_uri = str(data.get("$schema") or "")
    if "fair-data-schema" in schema_uri or "fair:resourceType" in data or "fair:label" in data:
        return SpecRef(spec="fairschema", version="1.0")

    # 2. MLCommons Croissant (1.0 / 1.1)
    conforms_strs = _flatten_strings(data.get("conformsTo")) + _flatten_strings(data.get("dct:conformsTo"))
    ctx_strs = _flatten_strings(data.get("@context"))
    for s in conforms_strs:
        if "mlcommons.org/croissant/1.1" in s:
            return SpecRef(spec="croissant", version="1.1")
        if "mlcommons.org/croissant" in s:
            return SpecRef(spec="croissant", version="1.0")
    if any("mlcommons.org/croissant/1.0" in s for s in ctx_strs):
        return SpecRef(spec="croissant", version="1.0")
    if any("mlcommons.org/croissant" in s for s in ctx_strs):
        return SpecRef(spec="croissant", version="1.1")

    # 3. CDIF 2.0 JSON-LD
    subject_of_strs = _flatten_strings(data.get("schema:subjectOf")) + _flatten_strings(data.get("dcterms:conformsTo"))
    all_cdif_hints = ctx_strs + conforms_strs + subject_of_strs
    if any("cdif.org" in s or "/cdif/" in s.lower() or "CDIF" in s for s in all_cdif_hints):
        profile: str | None = None
        joined = " ".join(all_cdif_hints).lower()
        if "complete" in joined:
            profile = "complete"
        elif "data_description" in joined or "datadescription" in joined:
            profile = "data_description"
        elif "discovery" in joined:
            profile = "discovery"
        return SpecRef(spec="cdif", version="2.0", profile=profile)

    # 4. DDI-CDI JSON-LD
    if any("ddialliance.org/Specification/DDI-CDI" in s for s in ctx_strs):
        return SpecRef(spec="ddi-cdi", version="1.0")

    # 5. DCAT JSON-LD
    raw_types = _flatten_strings(data.get("@type"))
    if isinstance(data.get("@graph"), list):
        for node in data["@graph"]:
            if isinstance(node, dict):
                raw_types.extend(_flatten_strings(node.get("@type")))
    if any(t in {"dcat:Dataset", "http://www.w3.org/ns/dcat#Dataset"} for t in raw_types) or any(
        "www.w3.org/ns/dcat#" in s for s in ctx_strs
    ):
        dumped = json.dumps(data)
        if "hvdCategory" in dumped or "reg_impl/2023/138" in dumped:
            return SpecRef(spec="dcat", version="3.0", profile="ap-hvd")
        return SpecRef(spec="dcat", version="3.0")

    # 6. Socrata SODA / View JSON
    cols = data.get("columns")
    if isinstance(cols, list) and (
        "viewType" in data
        or "rowsUpdatedAt" in data
        or any(isinstance(c, dict) and "fieldName" in c and "dataTypeName" in c for c in cols)
    ):
        return SpecRef(spec="socrata", version="2.1")

    # 7. IHSN NADA / World Bank Metadata JSON
    _nada_blocks = (
        "study_desc",
        "doc_desc",
        "document_description",
        "table_description",
        "series_description",
        "project_desc",
        "image_description",
    )
    candidate_dicts = [data]
    if isinstance(data.get("metadata"), dict):
        candidate_dicts.append(data["metadata"])
    if isinstance(data.get("dataset"), dict):
        ds = data["dataset"]
        candidate_dicts.append(ds)
        if isinstance(ds.get("metadata"), dict):
            candidate_dicts.append(ds["metadata"])
    for cand in candidate_dicts:
        if any(isinstance(cand.get(k), dict) for k in _nada_blocks):
            return SpecRef(spec="nada", version="5.0")

    # 8. Dataverse Metadata JSON (Native API envelope, dataverse_json export, or bare datasetVersion)
    dv_candidates: list[Any] = [data]
    if isinstance(data.get("datasetVersion"), dict):
        dv_candidates.append(data["datasetVersion"])
    if isinstance(data.get("latestVersion"), dict):
        dv_candidates.append(data["latestVersion"])
    data_block = data.get("data")
    if isinstance(data_block, dict):
        if isinstance(data_block.get("latestVersion"), dict):
            dv_candidates.append(data_block["latestVersion"])
        if isinstance(data_block.get("datasetVersion"), dict):
            dv_candidates.append(data_block["datasetVersion"])
    for cand in dv_candidates:
        mb = cand.get("metadataBlocks") if isinstance(cand, dict) else None
        citation = mb.get("citation") if isinstance(mb, dict) else None
        if isinstance(citation, dict) and isinstance(citation.get("fields"), list):
            return SpecRef(spec="dataverse", version="6.0")

    return None


def _sniff_python_object(source: Any) -> SpecRef | None:
    cls_name = type(source).__name__
    mod_name = type(source).__module__

    if cls_name == "codeBookType" or "ddicodebook" in mod_name:
        cb_ver = getattr(source, "version", None)
        return SpecRef(spec="ddi-c", version=str(cb_ver) if cb_ver else "2.6")
    if "ddilifecycle.model_3_3" in mod_name:
        return SpecRef(spec="ddi-l", version="3.3")
    if "ddilifecycle" in mod_name:
        return SpecRef(spec="ddi-l", version="4.0")
    if cls_name == "DatasetSchema" and "fairschema" in mod_name:
        return SpecRef(spec="fairschema", version="1.0")
    if cls_name == "SocrataDataset" or (
        "socrata" in mod_name and hasattr(source, "data") and hasattr(source, "server")
    ):
        return SpecRef(spec="socrata", version="2.1")
    if cls_name == "DataverseDataset" or ("dataverse" in mod_name and hasattr(source, "build_metadata")):
        return SpecRef(spec="dataverse", version="6.0")

    # rdflib.Graph
    if hasattr(source, "triples") and hasattr(source, "subjects"):
        try:
            from rdflib import DCAT, RDF, URIRef

            if next(source.subjects(RDF.type, DCAT.Dataset), None) is not None:
                hvd_pred = URIRef("http://data.europa.eu/r5r/hvdCategory")
                if next(source.triples((None, hvd_pred, None)), None) is not None:
                    return SpecRef(spec="dcat", version="3.0", profile="ap-hvd")
                return SpecRef(spec="dcat", version="3.0")
            for _s, _p, o in source.triples((None, RDF.type, None)):
                o_str = str(o)
                if "ddialliance.org/Specification/DDI-CDI" in o_str:
                    return SpecRef(spec="ddi-cdi", version="1.0")
        except Exception:
            pass

    return None


def detect_spec(source: Any) -> SpecRef:
    """Auto-detect the specification (and version/profile when available) of ``source``.

    Accepts a file :class:`~pathlib.Path`, raw metadata string (XML, JSON, JSON-LD,
    Turtle/RDF), parsed JSON ``dict``, or supported Python model object
    (``codeBookType``, ``DatasetSchema``, ``SocrataDataset``, ``rdflib.Graph``).

    Raises:
        ValueError: If the specification cannot be determined from ``source``.
    """
    if isinstance(source, dict):
        detected = _sniff_json_dict(source)
        if detected is not None:
            return detected
        raise ValueError("Could not detect specification from dict. Pass source_spec / --from explicitly.")

    text: str | None = None
    if isinstance(source, Path):
        text = source.read_text(encoding="utf-8", errors="replace")
    elif isinstance(source, str):
        stripped = source.strip()
        if not stripped:
            raise ValueError("Cannot detect specification from an empty string.")
        if not stripped.startswith(("<", "{", "[", "@prefix", "PREFIX")):
            candidate = Path(stripped)
            if candidate.is_file():
                text = candidate.read_text(encoding="utf-8", errors="replace")
        if text is None:
            text = stripped
    else:
        detected = _sniff_python_object(source)
        if detected is not None:
            return detected
        raise ValueError(
            f"Could not detect specification for object of type '{type(source).__name__}'. "
            "Pass source_spec / --from explicitly."
        )

    stripped_text = text.lstrip()
    if stripped_text.startswith("<"):
        detected = _sniff_xml(stripped_text)
        if detected is not None:
            return detected
    elif stripped_text.startswith("{"):
        try:
            parsed = json.loads(stripped_text)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, dict):
            detected = _sniff_json_dict(parsed)
            if detected is not None:
                return detected
    else:
        detected = _sniff_rdf_text(stripped_text)
        if detected is not None:
            return detected

    raise ValueError(
        "Could not automatically detect metadata specification from source. Pass source_spec / --from explicitly."
    )
