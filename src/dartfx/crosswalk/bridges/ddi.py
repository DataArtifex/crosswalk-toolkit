"""Direct high-fidelity fast-path bridges for intra-DDI and FAIRSchema -> DDI exports."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from dartfx.crosswalk.base import DirectBridge


class DdiCodebookToLifecycleBridge(DirectBridge):
    """Direct bridge ``ddi-c -> ddi-l`` delegating to ``dartfx-ddi``."""

    source_spec = "ddi-c"
    target_spec = "ddi-l"

    def convert(
        self,
        source: Any,
        version: str | None = None,
        profile: str | None = None,
        **options: Any,
    ) -> Any:
        """Convert DDI-Codebook XML/model into DDI-Lifecycle via ``CodebookToLifecycleConverter``."""
        _ = profile
        try:
            from dartfx.ddi.ddicodebook.converters.ddil_converter import CodebookToLifecycleConverter
            from dartfx.ddi.ddicodebook.model import codeBookType
            from dartfx.ddi.ddicodebook.utils import loadxml, loadxmlstring
        except ImportError as err:
            raise ImportError(
                "DDI-Codebook -> DDI-Lifecycle bridge requires 'dartfx-ddi'. "
                "Install with: pip install 'dartfx-crosswalk[ddi]'"
            ) from err

        if isinstance(source, codeBookType):
            cb = source
        elif isinstance(source, Path):
            cb = loadxml(str(source))
        elif isinstance(source, str):
            cb = loadxmlstring(source) if source.strip().startswith("<") else loadxml(source)
        else:
            raise TypeError(f"Unsupported DDI-Codebook source type: {type(source).__name__}")

        packaging = str(options.get("packaging") or "instance").strip().lower()
        if packaging not in ("instance", "resource_package"):
            raise ValueError(
                f"Unsupported DDI-Lifecycle packaging '{packaging}'. Use 'instance' or 'resource_package'."
            )
        include_variables = bool(options.get("include_variables", True))
        max_variables = options.get("max_variables")
        converter = CodebookToLifecycleConverter(
            codebook=cb,
            agency=str(options.get("agency") or "org.example"),
            version=str(options.get("resource_version") or "1.0.0"),
            include_variables=include_variables,
            max_variables=int(max_variables) if max_variables is not None else None,
        )
        if (version or "4.0").startswith("3"):
            return converter.to_ddi33_xml(packaging=packaging)  # type: ignore[arg-type]
        return converter.to_ddi4_instance(packaging=packaging)  # type: ignore[arg-type]


class DdiCodebookToCdiBridge(DirectBridge):
    """Direct bridge ``ddi-c -> ddi-cdi`` delegating to ``dartfx-ddi``."""

    source_spec = "ddi-c"
    target_spec = "ddi-cdi"

    def convert(
        self,
        source: Any,
        version: str | None = None,
        profile: str | None = None,
        **options: Any,
    ) -> Any:
        """Convert DDI-Codebook XML/model into a DDI-CDI ``rdflib.Graph``."""
        _ = (version, profile)
        try:
            from dartfx.ddi.ddicodebook.model import codeBookType
            from dartfx.ddi.ddicodebook.utils import codebook_to_cdif_graph_with_stats, loadxml, loadxmlstring
        except ImportError as err:
            raise ImportError(
                "DDI-Codebook -> DDI-CDI bridge requires 'dartfx-ddi'. "
                "Install with: pip install 'dartfx-crosswalk[ddi]'"
            ) from err

        if isinstance(source, codeBookType):
            cb = source
        elif isinstance(source, Path):
            cb = loadxml(str(source))
        elif isinstance(source, str):
            cb = loadxmlstring(source) if source.strip().startswith("<") else loadxml(source)
        else:
            raise TypeError(f"Unsupported DDI-Codebook source type: {type(source).__name__}")

        graph, _stats = codebook_to_cdif_graph_with_stats(
            cb,
            base_uri=options.get("base_uri"),
            files=options.get("files"),
            use_skos=options.get("use_skos", True),
            max_variables=options.get("max_variables"),
            strict_ids=options.get("strict_ids", False),
            include_variables=bool(options.get("include_variables", True)),
        )
        return graph


class FairSchemaToDdiLifecycleBridge(DirectBridge):
    """Direct bridge ``fairschema -> ddi-l`` delegating to ``fairschema-toolkit``."""

    source_spec = "fairschema"
    target_spec = "ddi-l"

    def convert(
        self,
        source: Any,
        version: str | None = None,
        profile: str | None = None,
        **options: Any,
    ) -> Any:
        """Convert ``DatasetSchema`` (or path/dict) to DDI-Lifecycle XML or DDI 4 model."""
        _ = profile
        try:
            from dartfx.fairschema.exporters.base import DdiLifecycleVersion, ExportFlavor, ExportOptions
            from dartfx.fairschema.exporters.ddi_lifecycle import DdiLifecycleExporter
            from dartfx.fairschema.models import DatasetSchema
        except ImportError as err:
            raise ImportError(
                "FAIRSchema -> DDI-Lifecycle bridge requires 'dartfx-fairschema[ddi]'. "
                "Install with: pip install 'dartfx-crosswalk[fairschema,ddi]'"
            ) from err

        if isinstance(source, DatasetSchema):
            schema = source
        elif isinstance(source, dict):
            schema = DatasetSchema.model_validate(source)
        elif isinstance(source, (str, Path)):
            schema = DatasetSchema.model_validate_json(Path(source).read_text(encoding="utf-8"))
        else:
            raise TypeError(f"Unsupported FAIRSchema source type: {type(source).__name__}")

        ddi_ver = DdiLifecycleVersion.DDI_3_3 if (version or "4.0").startswith("3") else DdiLifecycleVersion.DDI_4_0
        export_opts = ExportOptions(
            flavor=ExportFlavor.DDI_LIFECYCLE,
            agency=options.get("agency"),
            version=options.get("resource_version"),
            ddi_lifecycle_version=ddi_ver,
        )
        exporter = DdiLifecycleExporter(export_opts)
        if ddi_ver == DdiLifecycleVersion.DDI_4_0:
            return exporter.to_ddi4(schema)[0]
        return exporter.to_ddi33_xml(schema)[0]


class FairSchemaToDdiCdiBridge(DirectBridge):
    """Direct bridge ``fairschema -> ddi-cdi`` delegating to ``fairschema-toolkit``."""

    source_spec = "fairschema"
    target_spec = "ddi-cdi"

    def convert(
        self,
        source: Any,
        version: str | None = None,
        profile: str | None = None,
        **options: Any,
    ) -> Any:
        """Convert ``DatasetSchema`` (or path/dict) to DDI-CDI ``rdflib.Graph``."""
        _ = (version, profile)
        try:
            from dartfx.fairschema.exporters.base import ExportFlavor, ExportOptions, RdfSerializationFormat
            from dartfx.fairschema.exporters.ddi_cdi import DdiCdiExporter
            from dartfx.fairschema.models import DatasetSchema
        except ImportError as err:
            raise ImportError(
                "FAIRSchema -> DDI-CDI bridge requires 'dartfx-fairschema[ddi]'. "
                "Install with: pip install 'dartfx-crosswalk[fairschema,ddi]'"
            ) from err

        if isinstance(source, DatasetSchema):
            schema = source
        elif isinstance(source, dict):
            schema = DatasetSchema.model_validate(source)
        elif isinstance(source, (str, Path)):
            schema = DatasetSchema.model_validate_json(Path(source).read_text(encoding="utf-8"))
        else:
            raise TypeError(f"Unsupported FAIRSchema source type: {type(source).__name__}")

        export_opts = ExportOptions(
            flavor=ExportFlavor.DDI_CDI,
            agency=options.get("agency"),
            version=options.get("resource_version"),
            rdf_format=RdfSerializationFormat.TURTLE,
        )
        exporter = DdiCdiExporter(export_opts)
        return exporter.to_rdf_graph(schema)[0]


class DdiLifecycleVersionBridge(DirectBridge):
    """Direct version bridge ``ddi-l@3.3 <-> ddi-l@4.0`` delegating to ``dartfx-ddi``."""

    source_spec = "ddi-l"
    target_spec = "ddi-l"

    def convert(
        self,
        source: Any,
        version: str | None = None,
        profile: str | None = None,
        **options: Any,
    ) -> Any:
        """Convert between DDI-Lifecycle 3.3 and 4.0 XML or Pydantic models.

        Options:
            as_xml (bool): When converting to 3.3, emit multi-namespace 3.3 XML (default ``True``
                when input is XML/Path or ``as_xml=True``, else returns ``model_3_3`` instance).
            strict (bool): Enforce strict DDI 3.3 compatibility (raises ``ValueError`` on
                4.0-only types/fields when ``True``).
            pretty (bool): Pretty-print XML output (default ``True``).
            wrap_fragment (bool): Wrap single fragment in ``<ddi:FragmentInstance>`` (default ``False``).
        """
        _ = profile
        try:
            from dartfx.ddi.ddilifecycle import from_ddi33_xml, model_3_3, to_ddi33_xml
            from dartfx.ddi.ddilifecycle.model_4_0_rc1 import CogsValue
        except ImportError as err:
            raise ImportError(
                "DDI-Lifecycle version bridge requires 'dartfx-ddi'. Install with: pip install 'dartfx-crosswalk[ddi]'"
            ) from err

        target_ver = (version or "4.0").strip()
        strict = bool(options.get("strict", False))
        pretty = bool(options.get("pretty", True))
        wrap_fragment = bool(options.get("wrap_fragment", False))
        is_xml_input = isinstance(source, (str, Path, bytes))
        as_xml = bool(options.get("as_xml", is_xml_input))

        if target_ver.startswith("4"):
            if isinstance(source, CogsValue):
                if "model_3_3" in type(source).__module__:
                    return model_3_3.to_ddi40(source)
                return source
            if isinstance(source, (str, Path, bytes)):
                return from_ddi33_xml(source, target_model="4.0")
            raise TypeError(f"Unsupported DDI-Lifecycle source type: {type(source).__name__}")

        # Target is DDI-Lifecycle 3.3
        if isinstance(source, CogsValue):
            obj_33 = source if "model_3_3" in type(source).__module__ else model_3_3.from_ddi40(source, strict=strict)
            if as_xml:
                return to_ddi33_xml(obj_33, pretty=pretty, strict=strict, wrap_fragment=wrap_fragment)
            return obj_33
        if isinstance(source, (str, Path, bytes)):
            obj_33 = from_ddi33_xml(source, target_model="3.3")
            if as_xml:
                return to_ddi33_xml(obj_33, pretty=pretty, strict=strict, wrap_fragment=wrap_fragment)
            return obj_33
        raise TypeError(f"Unsupported DDI-Lifecycle source type: {type(source).__name__}")
