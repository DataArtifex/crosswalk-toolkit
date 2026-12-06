"""Cross-specification compatibility, loss, and profile gap assessment."""

from __future__ import annotations

import csv
import io
from typing import Literal

from pydantic import BaseModel, Field

from dartfx.crosswalk.ir.models import FairMetadataIR
from dartfx.crosswalk.registry import MappingRegistry, MatchType, RequirementLevel, ResolvedMapping
from dartfx.crosswalk.spec import SpecRef

DiagnosticCategory = Literal["lost", "degraded", "missing_required", "missing_recommended"]

_MATCH_WEIGHT: dict[MatchType, float] = {
    "exactMatch": 1.0,
    "closeMatch": 0.85,
    "broadMatch": 0.65,
    "narrowMatch": 0.5,
    "unmapped": 0.0,
}


class FieldDiagnostic(BaseModel):
    """A single field-level loss, degradation, or profile-gap diagnostic."""

    ir_path: str
    category: DiagnosticCategory
    match: MatchType
    requirement: RequirementLevel = "optional"
    source_target_path: str | None = None
    target_path: str | None = None
    message: str


class CrosswalkReport(BaseModel):
    """Structured compatibility, loss, and profile-compliance report."""

    source: str
    target: str
    strategy: Literal["ir", "direct", "static"] = "ir"
    lost: list[FieldDiagnostic] = Field(default_factory=list)
    degraded: list[FieldDiagnostic] = Field(default_factory=list)
    missing_required: list[FieldDiagnostic] = Field(default_factory=list)
    missing_recommended: list[FieldDiagnostic] = Field(default_factory=list)
    exact_count: int = 0
    evaluated_count: int = 0
    fidelity_score: float = 1.0
    warnings: list[str] = Field(default_factory=list)

    def to_json(self, indent: int = 2) -> str:
        """Serialize the report to JSON."""
        return self.model_dump_json(indent=indent)

    def to_markdown(self) -> str:
        """Render a human-readable Markdown summary of the report."""
        lines = [
            f"### Crosswalk Report: `{self.source}` → `{self.target}`",
            "",
            f"- **Strategy**: `{self.strategy}`",
            f"- **Fidelity Score**: `{self.fidelity_score:.1%}` ({self.exact_count}/{self.evaluated_count} exact)",
            f"- **Lost**: {len(self.lost)} | **Degraded**: {len(self.degraded)} | "
            f"**Missing Required**: {len(self.missing_required)} | "
            f"**Missing Recommended**: {len(self.missing_recommended)}",
        ]
        for label, items in (
            ("Missing Required (Target Profile)", self.missing_required),
            ("Missing Recommended", self.missing_recommended),
            ("Lost / Dropped", self.lost),
            ("Degraded / Lossy", self.degraded),
        ):
            if items:
                lines.append("")
                lines.append(f"#### {label}")
                for item in items:
                    lines.append(f"- `{item.ir_path}` ({item.match}): {item.message}")
        return "\n".join(lines)


class MatrixCell(BaseModel):
    """Pairwise compatibility summary cell."""

    source: str
    target: str
    fidelity_score: float
    exact_count: int
    lost_count: int
    degraded_count: int
    evaluated_count: int


class CompatibilityMatrix(BaseModel):
    """Pairwise compatibility matrix across a list of specifications."""

    specs: list[str]
    cells: list[MatrixCell]

    def get_cell(self, source: str, target: str) -> MatrixCell | None:
        """Look up a cell by source and target spec string."""
        for cell in self.cells:
            if cell.source == source and cell.target == target:
                return cell
        return None

    def to_json(self, indent: int = 2) -> str:
        """Serialize the matrix to JSON."""
        return self.model_dump_json(indent=indent)

    def to_markdown(self) -> str:
        """Render a Markdown table of pairwise preservation fidelity scores."""
        header = "| Source \\ Target | " + " | ".join(f"`{s}`" for s in self.specs) + " |"
        sep = "| :--- | " + " | ".join(":---:" for _ in self.specs) + " |"
        rows = [header, sep]
        for src in self.specs:
            vals: list[str] = []
            for tgt in self.specs:
                if src == tgt:
                    vals.append("100%")
                else:
                    cell = self.get_cell(src, tgt)
                    vals.append(f"{cell.fidelity_score:.0%}" if cell else "—")
            rows.append(f"| `{src}` | " + " | ".join(vals) + " |")
        return "\n".join(rows)

    def to_csv(self) -> str:
        """Render a CSV matrix of pairwise preservation fidelity scores."""
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(["Source \\ Target", *self.specs])
        for src in self.specs:
            vals: list[str] = []
            for tgt in self.specs:
                if src == tgt:
                    vals.append("1.0000")
                else:
                    cell = self.get_cell(src, tgt)
                    vals.append(f"{cell.fidelity_score:.4f}" if cell else "")
            writer.writerow([src, *vals])
        return buf.getvalue()

    def to_latex(self) -> str:
        """Render a LaTeX ``tabular`` compatibility matrix for papers."""

        def _esc(val: str) -> str:
            return val.replace("_", "\\_")

        cols = "l" + "c" * len(self.specs)
        lines = [
            f"\\begin{{tabular}}{{{cols}}}",
            "\\hline",
            "Source $\\rightarrow$ Target & " + " & ".join(f"\\texttt{{{_esc(s)}}}" for s in self.specs) + " \\\\",
            "\\hline",
        ]
        for src in self.specs:
            vals: list[str] = []
            for tgt in self.specs:
                if src == tgt:
                    vals.append("100\\%")
                else:
                    cell = self.get_cell(src, tgt)
                    vals.append(f"{cell.fidelity_score * 100:.0f}\\%" if cell else "--")
            lines.append(f"\\texttt{{{_esc(src)}}} & " + " & ".join(vals) + " \\\\")
        lines.extend(["\\hline", "\\end{tabular}"])
        return "\n".join(lines)


class CompatibilityAssessor:
    """Computes static and instance-level compatibility, loss, and profile gaps."""

    def __init__(self, registry: MappingRegistry | None = None) -> None:
        self.registry = registry or MappingRegistry()

    def assess_specs(self, source: SpecRef | str, target: SpecRef | str) -> CrosswalkReport:
        """Assess theoretical compatibility between two specification references."""
        src_ref = SpecRef.parse(source).resolved()
        tgt_ref = SpecRef.parse(target).resolved()
        src_map = self.registry.resolve_mappings(src_ref)
        tgt_map = self.registry.resolve_mappings(tgt_ref)

        source_supported = {k for k, v in src_map.items() if v.match != "unmapped"}
        return self._evaluate(
            source_label=str(src_ref),
            target_label=str(tgt_ref),
            strategy="static",
            present_paths=source_supported,
            src_map=src_map,
            tgt_map=tgt_map,
            same_spec=src_ref.spec == tgt_ref.spec,
        )

    def assess_instance(
        self,
        ir: FairMetadataIR,
        target: SpecRef | str,
        strategy: Literal["ir", "direct"] = "ir",
    ) -> CrosswalkReport:
        """Assess actual loss and profile gaps for a populated ``FairMetadataIR``."""
        tgt_ref = SpecRef.parse(target).resolved()
        src_str = ir.provenance.source_spec or "ir"
        if ir.provenance.source_version and "@" not in src_str:
            src_str = f"{src_str}@{ir.provenance.source_version}"

        src_map: dict[str, ResolvedMapping] = {}
        same_spec = False
        try:
            src_ref = SpecRef.parse(src_str).resolved()
            src_map = self.registry.resolve_mappings(src_ref)
            same_spec = src_ref.spec == tgt_ref.spec
        except Exception:
            pass

        tgt_map = self.registry.resolve_mappings(tgt_ref)
        return self._evaluate(
            source_label=src_str,
            target_label=str(tgt_ref),
            strategy=strategy,
            present_paths=ir.populated_paths(),
            src_map=src_map,
            tgt_map=tgt_map,
            same_spec=same_spec,
        )

    def _evaluate(
        self,
        source_label: str,
        target_label: str,
        strategy: Literal["ir", "direct", "static"],
        present_paths: set[str],
        src_map: dict[str, ResolvedMapping],
        tgt_map: dict[str, ResolvedMapping],
        same_spec: bool = False,
    ) -> CrosswalkReport:
        lost: list[FieldDiagnostic] = []
        degraded: list[FieldDiagnostic] = []
        missing_required: list[FieldDiagnostic] = []
        missing_recommended: list[FieldDiagnostic] = []

        exact_count = 0
        total_weight = 0.0
        evaluated_count = 0

        for path in sorted(present_paths):
            tgt_rule = tgt_map.get(path)
            src_rule = src_map.get(path)
            src_tp = src_rule.target_path if src_rule else None

            if tgt_rule is None or tgt_rule.match == "unmapped":
                lost.append(
                    FieldDiagnostic(
                        ir_path=path,
                        category="lost",
                        match="unmapped",
                        requirement=tgt_rule.requirement if tgt_rule else "optional",
                        source_target_path=src_tp,
                        target_path=None,
                        message=(tgt_rule.loss_note if tgt_rule and tgt_rule.loss_note else None)
                        or f"Not supported by target '{target_label}'.",
                    )
                )
                evaluated_count += 1
            else:
                same_spec_preserved = (
                    same_spec
                    and src_rule is not None
                    and src_rule.match != "unmapped"
                    and _MATCH_WEIGHT[tgt_rule.match] >= _MATCH_WEIGHT[src_rule.match]
                )
                if same_spec_preserved or tgt_rule.match == "exactMatch":
                    total_weight += 1.0
                    evaluated_count += 1
                    exact_count += 1
                else:
                    weight = _MATCH_WEIGHT[tgt_rule.match]
                    total_weight += weight
                    evaluated_count += 1
                    degraded.append(
                        FieldDiagnostic(
                            ir_path=path,
                            category="degraded",
                            match=tgt_rule.match,
                            requirement=tgt_rule.requirement,
                            source_target_path=src_tp,
                            target_path=tgt_rule.target_path,
                            message=tgt_rule.loss_note
                            or f"Mapped with '{tgt_rule.match}' to '{tgt_rule.target_path}'.",
                        )
                    )

        for path, tgt_rule in tgt_map.items():
            if tgt_rule.match == "unmapped":
                continue
            if path not in present_paths:
                if tgt_rule.requirement == "required":
                    missing_required.append(
                        FieldDiagnostic(
                            ir_path=path,
                            category="missing_required",
                            match=tgt_rule.match,
                            requirement="required",
                            target_path=tgt_rule.target_path,
                            message=f"Required by '{target_label}' ('{tgt_rule.target_path}'), but absent in source.",
                        )
                    )
                elif tgt_rule.requirement == "recommended":
                    missing_recommended.append(
                        FieldDiagnostic(
                            ir_path=path,
                            category="missing_recommended",
                            match=tgt_rule.match,
                            requirement="recommended",
                            target_path=tgt_rule.target_path,
                            message=f"Recommended by '{target_label}' ('{tgt_rule.target_path}'), absent in source.",
                        )
                    )

        fidelity = round(total_weight / evaluated_count, 4) if evaluated_count > 0 else 1.0
        return CrosswalkReport(
            source=source_label,
            target=target_label,
            strategy=strategy,
            lost=lost,
            degraded=degraded,
            missing_required=missing_required,
            missing_recommended=missing_recommended,
            exact_count=exact_count,
            evaluated_count=evaluated_count,
            fidelity_score=fidelity,
        )

    def build_matrix(self, specs: list[SpecRef | str]) -> CompatibilityMatrix:
        """Build a pairwise compatibility matrix across ``specs``."""
        resolved_labels = [str(SpecRef.parse(s).resolved()) for s in specs]
        cells: list[MatrixCell] = []
        for src in resolved_labels:
            for tgt in resolved_labels:
                if src == tgt:
                    continue
                rep = self.assess_specs(src, tgt)
                cells.append(
                    MatrixCell(
                        source=src,
                        target=tgt,
                        fidelity_score=rep.fidelity_score,
                        exact_count=rep.exact_count,
                        lost_count=len(rep.lost),
                        degraded_count=len(rep.degraded),
                        evaluated_count=rep.evaluated_count,
                    )
                )
        return CompatibilityMatrix(specs=resolved_labels, cells=cells)

    def build_coverage_report(
        self,
        specs: list[SpecRef | str],
        *,
        domains: list[str] | None = None,
    ) -> object:
        """Build an in-depth property-by-standard coverage report across ``specs``."""
        from dartfx.crosswalk.report import build_coverage_report

        return build_coverage_report(self, specs, domains=domains)

    def export_sssom_tsv(self, specs: list[SpecRef | str] | None = None) -> str:
        """Export declarative mappings in SSSOM-compatible TSV format."""
        buf = io.StringIO()
        writer = csv.writer(buf, delimiter="\t", lineterminator="\n")
        writer.writerow(
            [
                "subject_id",
                "predicate_id",
                "object_id",
                "object_label",
                "mapping_justification",
                "comment",
            ]
        )
        target_specs = (
            [SpecRef.parse(s).resolved() for s in specs]
            if specs
            else [SpecRef.parse(d.spec).resolved() for d in self.registry.list_specs()]
        )
        for ref in target_specs:
            resolved = self.registry.resolve_mappings(ref)
            for ir_path, rule in resolved.items():
                if rule.match == "unmapped" or not rule.target_path:
                    continue
                writer.writerow(
                    [
                        f"ir:{ir_path}",
                        f"skos:{rule.match}",
                        f"{ref}:{rule.target_path}",
                        rule.target_path,
                        "semapv:ManualMappingCuration",
                        rule.loss_note or "",
                    ]
                )
        return buf.getvalue()
