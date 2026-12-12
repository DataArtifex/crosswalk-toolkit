"""SpecValidator dispatcher for DDI-Lifecycle."""

from __future__ import annotations

from typing import Any

from dartfx.crosswalk.base import SpecValidator
from dartfx.utils.validation import ValidationReport


class DdiLifecycleValidator(SpecValidator):
    """Validate DDI-Lifecycle artifacts via ``dartfx.ddi.ddilifecycle.validator.validate_lifecycle``."""

    spec_id = "ddi-l"
    supported_profiles = ("recommended", "schema")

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
        from dartfx.ddi.ddilifecycle.validator import validate_lifecycle

        return validate_lifecycle(
            payload,
            version=version or "4.0",
            profile=profile or "recommended",
            strict=strict,
            include_profile=include_profile,
            max_issues=max_issues,
        )
