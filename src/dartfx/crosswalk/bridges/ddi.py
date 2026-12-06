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

        converter = CodebookToLifecycleConverter(
            codebook=cb,
            agency=str(options.get("agency") or "org.example"),
            version=str(options.get("resource_version") or "1.0.0"),
        )
        if (version or "4.0").startswith("3"):
            return converter.to_ddi33_xml()
        return converter.to_ddi4()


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
