"""SpecValidator dispatcher for MLCommons Croissant."""

from __future__ import annotations

from typing import Any

from dartfx.crosswalk.base import SpecValidator
from dartfx.utils.validation import ValidationReport


class CroissantValidator(SpecValidator):
    """Validate Croissant JSON-LD artifacts via ``dartfx.croissant.validator.validate_croissant``."""

    spec_id = "croissant"
    supported_profiles = ("default", "rai")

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
        del include_shacl
        from dartfx.croissant.validator import validate_croissant

        return validate_croissant(
            payload,
            version=version or "1.1",
            profile=profile,
            strict=strict,
            include_profile=include_profile,
            max_issues=max_issues,
        )
