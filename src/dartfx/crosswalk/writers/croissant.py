"""MLCommons Croissant (1.0 & 1.1) writer from FairMetadataIR."""

from __future__ import annotations

from typing import Any

from dartfx.crosswalk.base import SpecWriter
from dartfx.crosswalk.ir.models import (
    FairMetadataIR,
    allocate_variables_per_file,
    pick_text,
    to_i18n_dict,
)


def _ir_dtype_to_croissant(dtype: str, mlc: Any) -> Any:
    mapping = {
        "integer": mlc.DataType.INTEGER,
        "number": mlc.DataType.FLOAT,
        "float": mlc.DataType.FLOAT,
        "boolean": mlc.DataType.BOOL,
        "date": mlc.DataType.DATE,
        "datetime": mlc.DataType.DATE,
        "string": mlc.DataType.TEXT,
    }
    return mapping.get(dtype, mlc.DataType.TEXT)


class CroissantWriter(SpecWriter):
    """Writes ``FairMetadataIR`` to MLCommons Croissant 1.0 or 1.1 JSON-LD."""

    spec_id = "croissant"
    supported_versions = ("1.1", "1.0")

    def write(
        self,
        ir: FairMetadataIR,
        version: str | None = None,
        profile: str | None = None,
        **options: Any,
    ) -> dict[str, Any]:
        """Serialize ``ir`` to Croissant 1.0 or 1.1 JSON-LD dict."""
        _ = profile
        try:
            import mlcroissant as mlc
            from mlcroissant._src.core.context import CroissantVersion

            from dartfx.croissant.utils import infer_encoding_format, sanitize_croissant_id
        except ImportError as err:
            raise ImportError(
                "Croissant writing requires 'dartfx-croissant' and 'mlcroissant'. "
                "Install with: pip install 'dartfx-crosswalk[croissant]'"
            ) from err

        ver = (version or "1.1").strip()
        is_v11 = ver.startswith("1.1")
        conforms_to = CroissantVersion.V_1_1 if is_v11 else CroissantVersion.V_1_0
        context = mlc.Context(is_live_dataset=True, conforms_to=conforms_to)

        ds_id = ir.identification.id or "dataset"
        title_str = pick_text(ir.descriptive.title) or ds_id
        desc_str = pick_text(ir.descriptive.abstract)

        files = list(ir.distributions.files)
        if req_files := options.get("files"):
            wanted = {str(x).strip() for x in req_files if str(x).strip()}
            matched = [f for f in files if f.id in wanted or f.name in wanted]
            if not matched:
                avail = ", ".join(f.id for f in files) or "(none)"
                raise ValueError(f"Requested file(s) {sorted(wanted)} not found. Available files: {avail}")
            files = matched
        include_variables = bool(options.get("include_variables", True))
        if not files and ir.structure.variables:
            from dartfx.crosswalk.ir.models import DistributionFile

            files = [DistributionFile(id="F1", name=f"{ds_id}.csv", media_type="text/csv")]
        if include_variables and (not files or not ir.structure.variables):
            raise ValueError("Croissant metadata requires tabular file and variable metadata.")

        selected_file_ids = {f.id for f in files}
        if include_variables and files:
            candidate_vars = [v for v in ir.structure.variables if (v.file_id or files[0].id) in selected_file_ids]
            max_vars = options.get("max_variables")
            selected_vars, _ = allocate_variables_per_file(candidate_vars, max_variables=max_vars)
        else:
            selected_vars = []
        include_codes = bool(options.get("include_codes", True))
        max_codes = int(options.get("max_codes", 100))

        publishers: list[mlc.Organization | mlc.Person] = [
            mlc.Organization(name=p.name, url=p.url) for p in ir.agents.publishers if p.name
        ]
        creators: list[mlc.Organization | mlc.Person] = [
            mlc.Person(name=c.name, url=c.url) if c.agent_type == "person" else mlc.Organization(name=c.name, url=c.url)
            for c in ir.agents.creators
            if c.name
        ]
        lic_list: list[mlc.CreativeWork | str] | None = (
            [ir.access_and_rights.license] if ir.access_and_rights.license else None
        )

        file_objects: list[mlc.FileObject] = []
        file_id_to_obj_id: dict[str, str] = {}
        for f in files:
            raw_obj_id = f.id if f.id.startswith("file_") else f"file_{f.id}_{f.name}"
            obj_id = sanitize_croissant_id(raw_obj_id)
            content_url = f.download_url or ir.identification.landing_page or f"urn:file:{f.id}"
            enc_fmt = infer_encoding_format(f.name, f.media_type)
            file_objects.append(
                mlc.FileObject(
                    ctx=context,
                    id=obj_id,
                    name=f.name,
                    description=pick_text(f.description),
                    content_url=str(content_url),
                    encoding_formats=[enc_fmt],
                    md5=f.checksum.value if f.checksum and f.checksum.algorithm.upper() == "MD5" else None,
                    sha256=f.checksum.value if f.checksum and f.checksum.algorithm.upper() == "SHA256" else None,
                )
            )
            file_id_to_obj_id[f.id] = obj_id

        vars_by_file: dict[str, list[Any]] = {f.id: [] for f in files}
        for var in selected_vars:
            target_fid = var.file_id if var.file_id in vars_by_file else files[0].id
            vars_by_file[target_fid].append(var)

        record_sets: list[mlc.RecordSet] = []
        code_record_sets: list[mlc.RecordSet] = []
        concept_by_fid: dict[str, list[str]] = {}
        is_multifile = len(files) > 1

        for f in files:
            f_vars = vars_by_file.get(f.id, [])
            rs_id = sanitize_croissant_id(f"recordset_{f.id}" if is_multifile else "default")
            obj_id = file_id_to_obj_id[f.id]
            fields: list[mlc.Field] = []

            for var in f_vars:
                field_id = sanitize_croissant_id(f"{rs_id}/{var.name}")
                v_desc: Any
                if is_v11 and isinstance(var.description, dict) and len(var.description) > 1:
                    v_desc = to_i18n_dict(var.description)
                else:
                    v_desc = pick_text(var.label) or pick_text(var.description) or pick_text(var.question_text)

                dtype = _ir_dtype_to_croissant(var.data_type, mlc)
                eq_props = [var.concept_ref] if (is_v11 and var.concept_ref) else None

                field_kwargs: dict[str, Any] = {
                    "ctx": context,
                    "id": field_id,
                    "name": var.name,
                    "description": v_desc,
                    "data_types": [dtype],
                    "source": mlc.Source(file_object=obj_id, extract=mlc.Extract(ctx=context, column=var.name)),
                }
                if is_v11:
                    if eq_props:
                        field_kwargs["equivalentProperty"] = eq_props
                        concept_by_fid[field_id] = eq_props
                    if var.is_array:
                        field_kwargs["is_array"] = True
                elif var.is_array:
                    field_kwargs["repeated"] = True

                field = mlc.Field(**field_kwargs)

                if include_codes and var.codelist_id and var.codelist_id in ir.codelists:
                    cl = ir.codelists[var.codelist_id]
                    if cl.categories:
                        code_rs_id = sanitize_croissant_id(f"{rs_id}_{var.name}_codes")
                        val_fid = f"{code_rs_id}/value"
                        lbl_fid = f"{code_rs_id}/label"
                        code_fields = [
                            mlc.Field(
                                ctx=context,
                                id=val_fid,
                                name="value",
                                description="Code value",
                                data_types=[mlc.DataType.TEXT],
                            ),
                            mlc.Field(
                                ctx=context,
                                id=lbl_fid,
                                name="label",
                                description="Code label",
                                data_types=[mlc.DataType.TEXT],
                            ),
                        ]
                        records = [
                            {val_fid: c.value, lbl_fid: pick_text(c.label) or c.value}
                            for c in cl.categories[:max_codes]
                        ]
                        rs_kwargs: dict[str, Any] = {
                            "ctx": context,
                            "id": code_rs_id,
                            "name": f"{var.name}_codes",
                            "description": f"Code list for {var.name}",
                            "fields": code_fields,
                            "data": records,
                        }
                        if is_v11:
                            rs_kwargs["is_enumeration"] = True
                        code_record_sets.append(mlc.RecordSet(**rs_kwargs))
                        field.references = mlc.Source(id=val_fid)

                fields.append(field)

            if fields:
                record_sets.append(
                    mlc.RecordSet(
                        ctx=context,
                        id=rs_id,
                        name=f.name,
                        description=pick_text(f.description),
                        fields=fields,
                    )
                )

        meta_name: Any = (
            to_i18n_dict(ir.descriptive.title)
            if (is_v11 and isinstance(ir.descriptive.title, dict) and len(ir.descriptive.title) > 1)
            else title_str
        )
        meta_desc: Any = (
            to_i18n_dict(ir.descriptive.abstract)
            if (is_v11 and isinstance(ir.descriptive.abstract, dict) and len(ir.descriptive.abstract) > 1)
            else desc_str
        )

        coll_mode = pick_text(ir.methodology.collection_mode) if is_v11 else None
        access_rights = ir.access_and_rights.access_rights if is_v11 else None
        lineage_notes = ir.provenance.lineage_notes if (is_v11 and ir.provenance.lineage_notes) else None
        metadata = mlc.Metadata(
            ctx=context,
            id=ds_id,
            name=meta_name,
            description=meta_desc,
            url=ir.identification.landing_page or f"urn:dataset:{ds_id}",
            version=ir.identification.version,
            license=lic_list,
            cite_as=pick_text(ir.access_and_rights.citation),
            creators=creators,
            publisher=publishers,
            keywords=ir.descriptive.keywords or None,
            in_language=ir.descriptive.languages or None,
            same_as=[f"https://doi.org/{ir.identification.doi}"] if ir.identification.doi else None,
            distribution=file_objects,  # type: ignore[arg-type]
            record_sets=record_sets + code_record_sets,
            data_collection=pick_text(ir.methodology.sampling) if is_v11 else None,
            data_collection_type=[coll_mode] if coll_mode else None,
            data_use_cases=[access_rights] if access_rights else None,
            data_preprocessing_protocol=lineage_notes,
        )
        payload = dict(metadata.to_json())
        if is_v11:
            payload["conformsTo"] = "http://mlcommons.org/croissant/1.1"
            if ir.coverage.temporal and "rai:dataCollectionTimeFrame" not in payload:
                t0 = ir.coverage.temporal[0]
                tf = "/".join(x for x in (t0.start, t0.end) if x)
                if tf:
                    payload["rai:dataCollectionTimeFrame"] = tf
            if concept_by_fid:
                for rs in payload.get("recordSet", []):
                    for fdict in rs.get("field", []):
                        fid = fdict.get("@id")
                        if (
                            isinstance(fid, str)
                            and fid in concept_by_fid
                            and "equivalentProperty" not in fdict
                            and "cr:equivalentProperty" not in fdict
                        ):
                            fdict["equivalentProperty"] = concept_by_fid[fid]
        return payload
