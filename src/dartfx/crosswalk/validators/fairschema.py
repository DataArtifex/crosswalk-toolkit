"""SpecValidator dispatcher for FAIRSchema."""

from __future__ import annotations

from typing import Any

from dartfx.crosswalk.base import SpecValidator
from dartfx.utils.validation import ValidationReport


class FairSchemaValidator(SpecValidator):
    """Validate FAIRSchema JSON artifacts via ``dartfx.fairschema.qa.validate_fairschema``."""

    spec_id = "fairschema"
    supported_profiles = (
        "recommended",
        "cdif",
        "ai-ready",
        "schema",
        "ddi-c",
        "ddi-l",
        "ddi-cdi",
        "croissant",
        "dcat",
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
        from dartfx.fairschema.qa import validate_fairschema

        return validate_fairschema(
            payload,
            profile=profile or "recommended",
            strict=strict,
            include_profile=include_profile,
            max_issues=max_issues,
        )
