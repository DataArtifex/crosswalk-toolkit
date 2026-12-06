"""MLCommons Croissant (1.0 & 1.1) reader -> FairMetadataIR."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from dartfx.crosswalk.base import SpecReader
from dartfx.crosswalk.ir.models import (
    AccessAndRightsFacet,
    Agent,
    AgentsFacet,
    Checksum,
    CodeCategory,
    CodeList,
    CoverageFacet,
    DatasetRelation,
    DescriptiveFacet,
    DistributionFile,
    DistributionsFacet,
    FairMetadataIR,
    IdentificationFacet,
    MethodologyFacet,
    ProvenanceFacet,
    StructureFacet,
    TableStructure,
    TemporalRange,
    VariableField,
)


def _as_list(val: Any) -> list[Any]:
    if val is None:
        return []
    if isinstance(val, list):
        return val
    return [val]


def _croissant_dtype_to_ir(dtypes: Any) -> Any:
    items = _as_list(dtypes)
    if not items:
        return "string"
    joined = " ".join(str(d).lower() for d in items)
    if "integer" in joined:
        return "integer"
    if "float" in joined or "decimal" in joined:
        return "float"
    if "bool" in joined:
        return "boolean"
    if "datetime" in joined:
        return "datetime"
    if "date" in joined:
        return "date"
    return "string"


def _extract_code_row(row: dict[str, Any], rs_id: str) -> tuple[str, Any]:
    val_key = f"{rs_id}/value"
    lbl_key = f"{rs_id}/label"
    raw_val = row.get("value") if "value" in row else row.get(val_key)
    raw_lbl = row.get("label") if "label" in row else row.get(lbl_key)
    if raw_val is None:
        for k, v in row.items():
            if k.endswith("/value"):
                raw_val = v
                break
    if raw_lbl is None:
        for k, v in row.items():
            if k.endswith("/label"):
                raw_lbl = v
                break
    return ("" if raw_val is None else str(raw_val), raw_lbl)


class CroissantReader(SpecReader):
    """Reads Croissant 1.0 / 1.1 JSON-LD (dict, JSON string, path, or ``mlcroissant.Metadata``) into IR."""

    spec_id = "croissant"
    supported_versions = ("1.1", "1.0")

    def detect_version(self, source: Any) -> str | None:
        """Detect Croissant 1.0 vs 1.1 from ``conformsTo``."""
        raw = self._coerce_dict(source)
        conforms = str(raw.get("conformsTo") or raw.get("dct:conformsTo") or "")
        if "1.1" in conforms:
            return "1.1"
        if "1.0" in conforms:
            return "1.0"
        return "1.1"

    @staticmethod
    def _coerce_dict(source: Any) -> dict[str, Any]:
        if isinstance(source, dict):
            return source
        if hasattr(source, "to_json"):
            return dict(source.to_json())
        if isinstance(source, Path):
            return dict(json.loads(source.read_text(encoding="utf-8")))
        if isinstance(source, str):
            stripped = source.strip()
            if stripped.startswith("{"):
                return dict(json.loads(stripped))
            return dict(json.loads(Path(stripped).read_text(encoding="utf-8")))
        raise TypeError(f"Unsupported Croissant source type: {type(source).__name__}")

    def read(self, source: Any, **options: Any) -> FairMetadataIR:
        """Parse Croissant 1.0 or 1.1 JSON-LD into ``FairMetadataIR``."""
        _ = options
        raw = self._coerce_dict(source)
        version = self.detect_version(raw) or "1.1"

        ds_id = str(raw.get("@id") or raw.get("name") or "dataset")
        doi: str | None = None
        for sa in _as_list(raw.get("sameAs")):
            if isinstance(sa, str) and "doi.org/" in sa:
                doi = sa.split("doi.org/")[-1]
                break

        def _agents(val: Any, role: str) -> list[Agent]:
            out: list[Agent] = []
            for it in _as_list(val):
                if isinstance(it, str):
                    out.append(Agent(name=it, role=role))
                elif isinstance(it, dict) and it.get("name"):
                    atype = str(it.get("@type") or "").lower()
                    out.append(
                        Agent(
                            name=str(it["name"]),
                            agent_type="person" if "person" in atype else "organization",
                            role=role,
                            url=it.get("url"),
                        )
                    )
            return out

        files: list[DistributionFile] = []
        for idx, dist in enumerate(_as_list(raw.get("distribution"))):
            if not isinstance(dist, dict):
                continue
            chk = None
            if dist.get("sha256"):
                chk = Checksum(algorithm="SHA256", value=str(dist["sha256"]))
            elif dist.get("md5"):
                chk = Checksum(algorithm="MD5", value=str(dist["md5"]))
            enc = dist.get("encodingFormat")
            media = enc[0] if isinstance(enc, list) and enc else (str(enc) if enc else None)
            files.append(
                DistributionFile(
                    id=str(dist.get("@id") or f"F{idx + 1}"),
                    name=str(dist.get("name") or f"file_{idx + 1}"),
                    description=dist.get("description"),
                    download_url=dist.get("contentUrl"),
                    media_type=media,
                    checksum=chk,
                )
            )

        # Build code lists from inline RecordSets (*_codes or isEnumeration / cr:isEnumeration)
        raw_rsets = _as_list(raw.get("recordSet"))
        codelists: dict[str, CodeList] = {}
        code_rs_ids: set[str] = set()
        for rs in raw_rsets:
            if not isinstance(rs, dict):
                continue
            rs_id = str(rs.get("@id") or rs.get("name") or "")
            is_enum = bool(rs.get("isEnumeration") or rs.get("cr:isEnumeration"))
            if isinstance(rs.get("data"), list) and (is_enum or rs_id.endswith("_codes")):
                code_rs_ids.add(rs_id)
                cats: list[CodeCategory] = []
                for row in rs["data"]:
                    if isinstance(row, dict):
                        c_val, c_lbl = _extract_code_row(row, rs_id)
                        cats.append(CodeCategory(value=c_val, label=c_lbl))
                codelists[rs_id] = CodeList(id=rs_id, name=str(rs.get("name") or rs_id), categories=cats)

        tables: list[TableStructure] = []
        variables: list[VariableField] = []
        relations: list[DatasetRelation] = []
        for idx, rs in enumerate(raw_rsets):
            if not isinstance(rs, dict):
                continue
            rs_id = str(rs.get("@id") or rs.get("name") or f"rs_{idx + 1}")
            if rs_id in code_rs_ids:
                continue
            rs_name = str(rs.get("name") or rs_id)
            pkeys = [str(k.get("@id") if isinstance(k, dict) else k) for k in _as_list(rs.get("key"))]
            tables.append(TableStructure(id=rs_id, name=rs_name, description=rs.get("description"), primary_key=pkeys))

            for f in _as_list(rs.get("field")):
                if not isinstance(f, dict):
                    continue
                f_id = str(f.get("@id") or f.get("name") or "var")
                f_name = str(f.get("name") or f_id)
                src = f.get("source") or {}
                file_ref = None
                if isinstance(src, dict):
                    fo = src.get("fileObject")
                    file_ref = fo.get("@id") if isinstance(fo, dict) else fo

                eq_props = f.get("cr:equivalentProperty") or f.get("equivalentProperty")
                concept_ref = eq_props[0] if isinstance(eq_props, list) and eq_props else None
                if isinstance(eq_props, str):
                    concept_ref = eq_props

                # Link to code list if references points to a code RecordSet
                cl_id: str | None = None
                ref = f.get("references")
                if isinstance(ref, dict):
                    ref_field = ref.get("field")
                    if isinstance(ref_field, dict):
                        ref_target = str(ref_field.get("@id") or "")
                    elif ref_field:
                        ref_target = str(ref_field)
                    else:
                        ref_target = str(ref.get("@id") or "")
                    target_rs = ref_target.split("/")[0] if "/" in ref_target else ""
                    if target_rs in codelists:
                        cl_id = target_rs
                    elif ref_target:
                        relations.append(
                            DatasetRelation(
                                relation_type="foreignKey",
                                source_table=rs_id,
                                target_table=target_rs or ref_target,
                                source_fields=[f_name],
                                target_fields=[ref_target.split("/")[-1]],
                            )
                        )

                variables.append(
                    VariableField(
                        id=f_id,
                        name=f_name,
                        description=f.get("description"),
                        file_id=str(file_ref) if file_ref else (files[0].id if files else rs_id),
                        data_type=_croissant_dtype_to_ir(f.get("dataType")),
                        concept_ref=concept_ref,
                        is_array=bool(f.get("isArray") or f.get("cr:isArray") or f.get("repeated")),
                        codelist_id=cl_id,
                    )
                )

        lic_list = _as_list(raw.get("license"))
        lic = lic_list[0] if lic_list else None
        keywords = [str(k) for k in _as_list(raw.get("keywords"))]
        languages = [str(lang) for lang in _as_list(raw.get("inLanguage"))]

        # Croissant 1.1 RAI fields
        temporal: list[TemporalRange] = []
        raw_tf = raw.get("rai:dataCollectionTimeFrame") or raw.get("dataCollectionTimeFrame")
        if isinstance(raw_tf, str) and raw_tf.strip():
            if "/" in raw_tf:
                s_part, e_part = raw_tf.split("/", 1)
                temporal.append(TemporalRange(start=s_part.strip() or None, end=e_part.strip() or None))
            else:
                temporal.append(TemporalRange(start=raw_tf.strip()))

        use_cases = _as_list(raw.get("rai:dataUseCases") or raw.get("dataUseCases"))
        access_rights = str(use_cases[0]) if use_cases else None

        coll_types = _as_list(raw.get("rai:dataCollectionType") or raw.get("dataCollectionType"))
        collection_mode = str(coll_types[0]) if coll_types else None
        sampling = raw.get("rai:dataCollection") or raw.get("dataCollection")
        lineage_notes = [
            str(x)
            for x in _as_list(raw.get("rai:dataPreprocessingProtocol") or raw.get("dataPreprocessingProtocol"))
            if x
        ]

        return FairMetadataIR(
            identification=IdentificationFacet(
                id=ds_id,
                doi=doi,
                version=str(raw["version"]) if raw.get("version") is not None else None,
                landing_page=raw.get("url"),
            ),
            descriptive=DescriptiveFacet(
                title=raw.get("name") or ds_id,
                abstract=raw.get("description"),
                keywords=keywords,
                languages=languages,
            ),
            agents=AgentsFacet(
                creators=_agents(raw.get("creator"), "creator"),
                publishers=_agents(raw.get("publisher"), "publisher"),
            ),
            coverage=CoverageFacet(temporal=temporal),
            access_and_rights=AccessAndRightsFacet(
                license=str(lic) if lic else None,
                access_rights=access_rights,
                citation=raw.get("citeAs"),
            ),
            methodology=MethodologyFacet(
                sampling=str(sampling) if sampling else None,
                collection_mode=collection_mode,
            ),
            distributions=DistributionsFacet(files=files),
            structure=StructureFacet(tables=tables, variables=variables, relations=relations),
            codelists=codelists,
            provenance=ProvenanceFacet(
                source_spec="croissant",
                source_version=version,
                date_published=raw.get("datePublished"),
                date_modified=raw.get("dateModified"),
                lineage_notes=lineage_notes,
            ),
        )
