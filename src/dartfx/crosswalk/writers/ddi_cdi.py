"""DDI-CDI (RDF Graph) writer from FairMetadataIR."""

from __future__ import annotations

from typing import Any

from dartfx.crosswalk.base import SpecWriter
from dartfx.crosswalk.ir.models import FairMetadataIR
from dartfx.crosswalk.writers.ddi_codebook import DdiCodebookWriter


class DdiCdiWriter(SpecWriter):
    """Writes ``FairMetadataIR`` to a DDI-CDI ``rdflib.Graph``."""

    spec_id = "ddi-cdi"
    supported_versions = ("1.0",)

    def __init__(self) -> None:
        self.last_allocation_stats: dict[str, Any] = {}

    def write(
        self,
        ir: FairMetadataIR,
        version: str | None = None,
        profile: str | None = None,
        **options: Any,
    ) -> Any:
        """Convert ``ir`` into a DDI-CDI ``rdflib.Graph`` via ``DdiCodebookWriter``."""
        _ = (version, profile)
        try:
            from dartfx.ddi.ddicodebook.utils import codebook_to_cdif_graph_with_stats
        except ImportError as err:
            raise ImportError(
                "DDI-CDI writer requires 'dartfx-ddi'. Install with: pip install 'dartfx-crosswalk[ddi]'"
            ) from err

        cb = DdiCodebookWriter().write(ir, version="2.6", as_model=True)
        graph, stats = codebook_to_cdif_graph_with_stats(
            cb,
            base_uri=options.get("base_uri") or ir.identification.landing_page,
            files=options.get("files"),
            use_skos=options.get("use_skos", True),
            max_variables=options.get("max_variables"),
            strict_ids=options.get("strict_ids", False),
        )
        self.last_allocation_stats = stats
        return graph
