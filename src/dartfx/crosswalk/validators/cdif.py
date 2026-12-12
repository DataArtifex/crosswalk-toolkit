"""SpecValidator dispatcher for CDIF 2.0 profiles."""

from __future__ import annotations

from typing import Any

from dartfx.crosswalk.base import SpecValidator
from dartfx.utils.validation import ValidationReport


class CdifValidator(SpecValidator):
    """Validate CDIF artifacts via ``dartfx.cdif.validator.validate_cdif``."""

    spec_id = "cdif"
    supported_profiles = (
        "core",
        "discovery",
        "data_description",
        "data_structure",
        "provenance",
        "manifest",
        "codelist",
        "complete",
    )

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
        from dartfx.cdif.validator import validate_cdif

        return validate_cdif(
            payload,
            profile=profile,
            strict=strict,
            include_profile=include_profile,
            max_issues=max_issues,
        )
