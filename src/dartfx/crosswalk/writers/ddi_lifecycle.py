"""DDI-Lifecycle (4.0 JSON / 3.3 XML) writer from FairMetadataIR."""

from __future__ import annotations

from typing import Any

from dartfx.crosswalk.base import SpecWriter
from dartfx.crosswalk.ir.models import FairMetadataIR
from dartfx.crosswalk.writers.ddi_codebook import DdiCodebookWriter


class DdiLifecycleWriter(SpecWriter):
    """Writes ``FairMetadataIR`` to DDI-Lifecycle 4.0 (Pydantic/JSON) or 3.3 (multi-namespace XML)."""

    spec_id = "ddi-l"
    supported_versions = ("4.0", "3.3")

    def write(
        self,
        ir: FairMetadataIR,
        version: str | None = None,
        profile: str | None = None,
        **options: Any,
    ) -> Any:
        """Convert ``ir`` into DDI-Lifecycle via ``DdiCodebookWriter`` + ``CodebookToLifecycleConverter``."""
        _ = profile
        try:
            from dartfx.ddi.ddicodebook.converters.ddil_converter import CodebookToLifecycleConverter
        except ImportError as err:
            raise ImportError(
                "DDI-Lifecycle writer requires 'dartfx-ddi'. Install with: pip install 'dartfx-crosswalk[ddi]'"
            ) from err

        cb = DdiCodebookWriter().write(ir, version="2.6", as_model=True)
        converter = CodebookToLifecycleConverter(
            codebook=cb,
            agency=str(options.get("agency") or "org.example"),
            version=str(options.get("resource_version") or ir.identification.version or "1.0.0"),
        )
        if (version or "4.0").strip().startswith("3"):
            return converter.to_ddi33_xml()
        return converter.to_ddi4()
