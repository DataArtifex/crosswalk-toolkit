"""CDIF 2.0 JSON-LD reader -> FairMetadataIR."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from dartfx.crosswalk.base import SpecReader
from dartfx.crosswalk.ir.models import (
    AccessAndRightsFacet,
    Agent,
    AgentsFacet,
    DescriptiveFacet,
    DistributionFile,
    DistributionsFacet,
    FairMetadataIR,
    IdentificationFacet,
    ProvenanceFacet,
    StructureFacet,
    VariableField,
)


class CdifReader(SpecReader):
    """Reads CDIF 2.0 JSON-LD (dict, JSON string, path, or Pydantic CDIF model) into ``FairMetadataIR``."""

    spec_id = "cdif"
    supported_versions = ("2.0",)

    def read(self, source: Any, **options: Any) -> FairMetadataIR:
        """Parse CDIF 2.0 JSON-LD into ``FairMetadataIR``."""
        _ = options
        raw: dict[str, Any]
        if isinstance(source, dict):
            raw = source
        elif hasattr(source, "model_dump"):
            raw = source.model_dump(by_alias=True, exclude_none=True)
        elif isinstance(source, Path):
            raw = json.loads(source.read_text(encoding="utf-8"))
        elif isinstance(source, str):
            stripped = source.strip()
            raw = (
                json.loads(stripped)
                if stripped.startswith("{")
                else json.loads(Path(stripped).read_text(encoding="utf-8"))
            )
        else:
            raise TypeError(f"Unsupported CDIF source type: {type(source).__name__}")

        def _g(key: str) -> Any:
            return raw.get(key) if key in raw else raw.get(f"schema:{key}")

        ds_id = str(raw.get("@id") or _g("identifier") or _g("name") or "dataset")
        title = _g("name") or ds_id
        abstract = _g("description")
        kw = _g("keywords") or []
        keywords = [str(k) for k in kw] if isinstance(kw, list) else [str(kw)]

        def _agents(val: Any, role: str) -> list[Agent]:
            items = val if isinstance(val, list) else ([val] if val else [])
            out: list[Agent] = []
            for it in items:
                if isinstance(it, str):
                    out.append(Agent(name=it, role=role))
                elif isinstance(it, dict):
                    name = it.get("schema:name") or it.get("name")
                    if name:
                        out.append(Agent(name=str(name), role=role))
            return out

        def _as_list(val: Any) -> list[Any]:
            if val is None:
                return []
            return val if isinstance(val, list) else [val]

        files: list[DistributionFile] = []
        for idx, d in enumerate(_as_list(_g("distribution"))):
            if not isinstance(d, dict):
                continue
            raw_enc = d.get("schema:encodingFormat") or d.get("encodingFormat")
            media_type = (
                str(raw_enc[0]) if isinstance(raw_enc, list) and raw_enc else (str(raw_enc) if raw_enc else None)
            )
            raw_url = d.get("schema:contentUrl") or d.get("contentUrl")
            download_url = (
                str(raw_url[0]) if isinstance(raw_url, list) and raw_url else (str(raw_url) if raw_url else None)
            )
            files.append(
                DistributionFile(
                    id=str(d.get("@id") or f"F{idx + 1}"),
                    name=str(d.get("schema:name") or d.get("name") or f"file_{idx + 1}"),
                    download_url=download_url,
                    media_type=media_type,
                )
            )

        variables: list[VariableField] = []
        for idx, v in enumerate(_as_list(_g("variableMeasured"))):
            if not isinstance(v, dict):
                continue
            raw_name = v.get("schema:name") or v.get("name")
            raw_alt = v.get("schema:alternateName") or v.get("alternateName")
            alt_name = str(raw_alt[0]) if isinstance(raw_alt, list) and raw_alt else (str(raw_alt) if raw_alt else None)
            if alt_name:
                v_name = alt_name
                v_label = str(raw_name) if raw_name else None
            else:
                v_name = str(raw_name or f"var_{idx + 1}")
                v_label = None
            raw_unit = v.get("schema:unitText") or v.get("unitText")
            unit_val = (
                str(raw_unit[0]) if isinstance(raw_unit, list) and raw_unit else (str(raw_unit) if raw_unit else None)
            )
            variables.append(
                VariableField(
                    id=str(v.get("@id") or v_name),
                    name=v_name,
                    label=v_label,
                    description=v.get("schema:description") or v.get("description"),
                    file_id=files[0].id if files else "F1",
                    unit=unit_val,
                    concept_ref=(
                        v.get("schema:propertyID")[0]
                        if isinstance(v.get("schema:propertyID"), list) and v.get("schema:propertyID")
                        else v.get("schema:propertyID") or v.get("propertyID")
                    ),
                )
            )

        raw_lic = _g("license")
        lic_val: str | None = None
        if isinstance(raw_lic, list) and raw_lic:
            first_lic = raw_lic[0]
            if isinstance(first_lic, dict):
                lic_val = (
                    str(
                        first_lic.get("schema:url")
                        or first_lic.get("url")
                        or first_lic.get("schema:name")
                        or first_lic.get("name")
                        or ""
                    )
                    or None
                )
            else:
                lic_val = str(first_lic)
        elif isinstance(raw_lic, dict):
            lic_val = (
                str(
                    raw_lic.get("schema:url")
                    or raw_lic.get("url")
                    or raw_lic.get("schema:name")
                    or raw_lic.get("name")
                    or ""
                )
                or None
            )
        elif raw_lic:
            lic_val = str(raw_lic)

        return FairMetadataIR(
            identification=IdentificationFacet(
                id=ds_id,
                version=str(_g("version")) if _g("version") is not None else None,
                landing_page=_g("url"),
            ),
            descriptive=DescriptiveFacet(
                title=title,
                abstract=abstract,
                keywords=keywords,
            ),
            agents=AgentsFacet(
                creators=_agents(_g("creator"), "creator"),
                publishers=_agents(_g("publisher"), "publisher"),
            ),
            access_and_rights=AccessAndRightsFacet(license=lic_val),
            distributions=DistributionsFacet(files=files),
            structure=StructureFacet(variables=variables),
            provenance=ProvenanceFacet(
                source_spec="cdif",
                source_version="2.0",
                date_created=_g("dateCreated"),
                date_modified=_g("dateModified"),
            ),
        )
