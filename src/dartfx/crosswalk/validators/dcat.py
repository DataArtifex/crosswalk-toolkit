"""SpecValidator dispatcher for W3C DCAT / DCAT-AP / DCAT-AP HVD / DCAT-US."""

from __future__ import annotations

from typing import Any

from dartfx.crosswalk.base import SpecValidator
from dartfx.utils.validation import ValidationReport


class DcatValidator(SpecValidator):
    """Validate DCAT RDF artifacts via ``dartfx.dcat.validator.validate_dcat``."""

    spec_id = "dcat"
    supported_profiles = ("ap-hvd", "ap", "us", "w3c")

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
        from dartfx.dcat.validator import validate_dcat

        return validate_dcat(
            payload,
            profile=profile or "ap-hvd",
            strict=strict,
            include_shacl=include_shacl,
            include_profile=include_profile,
            max_issues=max_issues,
        )
