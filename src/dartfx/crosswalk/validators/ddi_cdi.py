"""SpecValidator dispatcher for DDI-CDI."""

from __future__ import annotations

from typing import Any

from dartfx.crosswalk.base import SpecValidator
from dartfx.utils.validation import ValidationReport


class DdiCdiValidator(SpecValidator):
    """Validate DDI-CDI RDF graphs via ``dartfx.ddi.ddicdi.utils.validate_ddi_cdi``."""

    spec_id = "ddi-cdi"
    supported_profiles = ("cdif", "schema")

    def validate(
        self,
        payload: Any,
        *,
        version: str | None = None,
        profile: str | None = None,
        strict: bool = False,
        include_profile: bool = True,
        include_shacl: bool = True,
        max_issues: int = 200,
    ) -> ValidationReport:
        del version
        from dartfx.ddi.ddicdi.utils import validate_ddi_cdi

        return validate_ddi_cdi(
            payload,
            profile=profile or "cdif",
            strict=strict,
            include_shacl=include_shacl,
            include_profile=include_profile,
            max_issues=max_issues,
        )
