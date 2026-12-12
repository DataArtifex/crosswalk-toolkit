"""SpecValidator dispatcher for DDI Codebook."""

from __future__ import annotations

from typing import Any

from dartfx.crosswalk.base import SpecValidator
from dartfx.utils.validation import ValidationReport


class DdiCodebookValidator(SpecValidator):
    """Validate DDI-Codebook artifacts via ``dartfx.ddi.ddicodebook.utils.validate_codebook``."""

    spec_id = "ddi-c"
    supported_profiles = ("recommended", "cessda", "ddi-lite", "cdif", "schema")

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
        del version, include_shacl
        from dartfx.ddi.ddicodebook.utils import validate_codebook

        return validate_codebook(
            payload,
            profile=profile or "recommended",
            strict=strict,
            include_profile=include_profile,
            max_issues=max_issues,
        )
