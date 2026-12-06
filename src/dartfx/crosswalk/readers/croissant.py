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
    DatasetRelation,
    DescriptiveFacet,
    DistributionFile,
    DistributionsFacet,
    FairMetadataIR,
    IdentificationFacet,
    ProvenanceFacet,
    StructureFacet,
    TableStructure,
    VariableField,
)


def _croissant_dtype_to_ir(dtypes: Any) -> Any:
    if isinstance(dtypes, str):
        dtypes = [dtypes]
    if not isinstance(dtypes, list):
        return "string"
    joined = " ".join(str(d).lower() for d in dtypes)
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


class CroissantReader(SpecReader):
    """Reads Croissant 1.0 / 1.1 JSON-LD (dict, JSON string, path, or ``mlcroissant.Metadata``) into IR."""

    spec_id = "croissant"
    supported_versions = ("1.0", "1.1")

    def detect_version(self, source: Any) -> str | None:
        """Detect Croissant 1.0 vs 1.1 from ``conformsTo``."""
        raw = self._coerce_dict(source)
        conforms = str(raw.get("conformsTo") or raw.get("dct:conformsTo") or "")
        if "1.1" in conforms:
            return "1.1"
        return "1.0"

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
        version = self.detect_version(raw) or "1.0"

        ds_id = str(raw.get("@id") or raw.get("name") or "dataset")
        same_as = raw.get("sameAs")
        doi: str | None = None
        if isinstance(same_as, str) and "doi.org/" in same_as:
            doi = same_as.split("doi.org/")[-1]

        def _agents(val: Any, role: str) -> list[Agent]:
            items = val if isinstance(val, list) else ([val] if val else [])
            out: list[Agent] = []
            for it in items:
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
        for idx, dist in enumerate(raw.get("distribution") or []):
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

        # Build code lists from inline RecordSets (*_codes or isEnumeration)
        raw_rsets = raw.get("recordSet") or []
        codelists: dict[str, CodeList] = {}
        code_rs_ids: set[str] = set()
        for rs in raw_rsets:
            if not isinstance(rs, dict):
                continue
            rs_id = str(rs.get("@id") or rs.get("name") or "")
            if isinstance(rs.get("data"), list) and (rs.get("isEnumeration") or rs_id.endswith("_codes")):
                code_rs_ids.add(rs_id)
                cats = [
                    CodeCategory(value=str(row.get("value", "")), label=row.get("label"))
                    for row in rs["data"]
                    if isinstance(row, dict)
                ]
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
            key_raw = rs.get("key")
            pkeys = [str(k.get("@id") if isinstance(k, dict) else k) for k in (key_raw or [])]
            tables.append(TableStructure(id=rs_id, name=rs_name, description=rs.get("description"), primary_key=pkeys))

            for f in rs.get("field") or []:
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
                    ref_target = str(ref_field.get("@id") if isinstance(ref_field, dict) else (ref_field or ""))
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
                        is_array=bool(f.get("isArray") or f.get("repeated")),
                        codelist_id=cl_id,
                    )
                )

        lic_raw = raw.get("license")
        lic = lic_raw[0] if isinstance(lic_raw, list) and lic_raw else lic_raw
        kw_raw = raw.get("keywords") or []
        keywords = [str(k) for k in kw_raw] if isinstance(kw_raw, list) else [str(kw_raw)]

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
            ),
            agents=AgentsFacet(
                creators=_agents(raw.get("creator"), "creator"),
                publishers=_agents(raw.get("publisher"), "publisher"),
            ),
            access_and_rights=AccessAndRightsFacet(
                license=str(lic) if lic else None,
                citation=raw.get("citeAs"),
            ),
            distributions=DistributionsFacet(files=files),
            structure=StructureFacet(tables=tables, variables=variables, relations=relations),
            codelists=codelists,
            provenance=ProvenanceFacet(
                source_spec="croissant",
                source_version=version,
                date_published=raw.get("datePublished"),
                date_modified=raw.get("dateModified"),
            ),
        )
