"""Specification reference parsing and canonical spec registry."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

DEFAULT_SPEC_VERSIONS: dict[str, str] = {
    "ddi-c": "2.6",
    "ddi-l": "4.0",
    "ddi-cdi": "1.0",
    "dcat": "3.0",
    "cdif": "2.0",
    "croissant": "1.1",
    "fairschema": "1.0",
}

DEFAULT_SPEC_PROFILES: dict[str, str] = {
    "dcat": "ap-hvd",
    "cdif": "complete",
}

SPEC_ALIASES: dict[str, str] = {
    "ddi": "ddi-c",
    "ddi-codebook": "ddi-c",
    "ddicodebook": "ddi-c",
    "ddi_codebook": "ddi-c",
    "ddic": "ddi-c",
    "ddi-lifecycle": "ddi-l",
    "ddil": "ddi-l",
    "ddicdi": "ddi-cdi",
    "ddi_cdi": "ddi-cdi",
    "fair-schema": "fairschema",
    "fair_schema": "fairschema",
}

KNOWN_SPECS: tuple[str, ...] = tuple(DEFAULT_SPEC_VERSIONS.keys())


def normalize_spec_name(name: str) -> str:
    """Normalize a specification identifier or alias to its canonical name."""
    cleaned = name.strip().lower()
    return SPEC_ALIASES.get(cleaned, cleaned)


class SpecRef(BaseModel):
    """Structured specification reference of the form ``spec[@version][:profile]``."""

    model_config = ConfigDict(frozen=True)

    spec: str
    version: str | None = None
    profile: str | None = None

    @classmethod
    def parse(cls, value: str | SpecRef) -> SpecRef:
        """Parse a string like ``'dcat@3.0:ap-hvd'`` or ``'croissant@1.1'`` into ``SpecRef``."""
        if isinstance(value, SpecRef):
            return value
        raw = value.strip()
        if not raw:
            raise ValueError("Specification reference cannot be empty.")

        profile: str | None = None
        if ":" in raw:
            head, profile_part = raw.split(":", 1)
            profile = profile_part.strip().lower() or None
        else:
            head = raw

        version: str | None = None
        if "@" in head:
            spec_part, ver_part = head.split("@", 1)
            version = ver_part.strip() or None
        else:
            spec_part = head

        spec = normalize_spec_name(spec_part)
        if not spec:
            raise ValueError(f"Invalid specification reference: '{value}'.")

        return cls(spec=spec, version=version, profile=profile)

    def resolved(self) -> SpecRef:
        """Return a copy with default version and profile populated when known."""
        return SpecRef(
            spec=self.spec,
            version=self.version or DEFAULT_SPEC_VERSIONS.get(self.spec),
            profile=self.profile or DEFAULT_SPEC_PROFILES.get(self.spec),
        )

    def __str__(self) -> str:
        """Format as ``spec[@version][:profile]``."""
        out = self.spec
        if self.version:
            out += f"@{self.version}"
        if self.profile:
            out += f":{self.profile}"
        return out
