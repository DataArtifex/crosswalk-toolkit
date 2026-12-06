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
            files.append(
                DistributionFile(
                    id=str(d.get("@id") or f"F{idx + 1}"),
                    name=str(d.get("schema:name") or d.get("name") or f"file_{idx + 1}"),
                    download_url=d.get("schema:contentUrl") or d.get("contentUrl"),
                    media_type=d.get("schema:encodingFormat") or d.get("encodingFormat"),
                )
            )

        variables: list[VariableField] = []
        for idx, v in enumerate(_as_list(_g("variableMeasured"))):
            if not isinstance(v, dict):
                continue
            v_name = str(v.get("schema:name") or v.get("name") or f"var_{idx + 1}")
            variables.append(
                VariableField(
                    id=str(v.get("@id") or v_name),
                    name=v_name,
                    description=v.get("schema:description") or v.get("description"),
                    file_id=files[0].id if files else "F1",
                    unit=v.get("schema:unitText") or v.get("unitText"),
                    concept_ref=(
                        v.get("schema:propertyID")[0]
                        if isinstance(v.get("schema:propertyID"), list) and v.get("schema:propertyID")
                        else v.get("schema:propertyID") or v.get("propertyID")
                    ),
                )
            )

        lic = _g("license")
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
            access_and_rights=AccessAndRightsFacet(license=str(lic) if lic else None),
            distributions=DistributionsFacet(files=files),
            structure=StructureFacet(variables=variables),
            provenance=ProvenanceFacet(
                source_spec="cdif",
                source_version="2.0",
                date_created=_g("dateCreated"),
                date_modified=_g("dateModified"),
            ),
        )
