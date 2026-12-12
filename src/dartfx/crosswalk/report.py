"""In-depth property-by-standard crosswalk coverage report and multi-format renderers."""

from __future__ import annotations

import csv
import html
import io
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from dartfx.crosswalk.assess import _MATCH_WEIGHT, CompatibilityAssessor, CompatibilityMatrix
from dartfx.crosswalk.registry import MatchType, RequirementLevel
from dartfx.crosswalk.spec import SpecRef

TEMPLATES_DIR = Path(__file__).parent / "templates"

_MD_MATCH_ICON: dict[MatchType, str] = {
    "exactMatch": "✓",
    "closeMatch": "≈",
    "broadMatch": "⊃",
    "narrowMatch": "⊂",
    "unmapped": "—",
}

_MD_REQ_BADGE: dict[RequirementLevel, str] = {
    "required": " **[REQ]**",
    "recommended": " *(rec)*",
    "optional": "",
}


class PropertySpecCell(BaseModel):
    """Mapping status of a single IR property in a specific standard/profile."""

    spec: str
    match: MatchType = "unmapped"
    weight: float = 0.0
    requirement: RequirementLevel = "optional"
    target_path: str | None = None
    loss_note: str | None = None


class PropertyRow(BaseModel):
    """One row of the property-by-standard crosswalk matrix."""

    ir_path: str
    label: str
    domain: str
    tier: Literal["core", "extended"] = "core"
    cells: dict[str, PropertySpecCell] = Field(default_factory=dict)
    supported_count: int = 0
    exact_count: int = 0
    coverage_ratio: float = 0.0


class DomainSummary(BaseModel):
    """Per-domain coverage summary across all compared specifications."""

    domain: str
    property_count: int
    spec_scores: dict[str, float] = Field(default_factory=dict)
    spec_supported: dict[str, int] = Field(default_factory=dict)


class SpecCoverageSummary(BaseModel):
    """Aggregate coverage and profile-constraint statistics for one specification."""

    spec: str
    label: str
    total_properties: int
    supported_count: int
    exact_count: int
    close_count: int
    broad_count: int
    narrow_count: int
    unmapped_count: int
    required_count: int
    recommended_count: int
    coverage_ratio: float
    weighted_score: float
    practices_score: float | None = None


class CrosswalkCoverageReport(BaseModel):
    """Comprehensive property-by-standard crosswalk report with multi-format renderers."""

    generated_at: str = Field(default_factory=lambda: datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"))
    specs: list[str]
    default_specs: list[str] = Field(default_factory=list)
    domains: list[str]
    spec_summaries: list[SpecCoverageSummary]
    domain_summaries: list[DomainSummary]
    rows: list[PropertyRow]
    matrix: CompatibilityMatrix

    def to_json(self, indent: int = 2) -> str:
        """Serialize the full report to JSON."""
        return self.model_dump_json(indent=indent)

    def to_csv(self) -> str:
        """Render a wide-format CSV with IR properties as rows and per-standard columns."""
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        header = ["domain", "tier", "ir_path", "label", "supported_specs", "coverage_pct"]
        for spec in self.specs:
            header.extend([f"{spec} [match]", f"{spec} [requirement]", f"{spec} [target_path]"])
        writer.writerow(header)

        for row in self.rows:
            out: list[str] = [
                row.domain,
                row.tier,
                row.ir_path,
                row.label,
                f"{row.supported_count}/{len(self.specs)}",
                f"{row.coverage_ratio * 100:.1f}",
            ]
            for spec in self.specs:
                cell = row.cells[spec]
                out.extend([cell.match, cell.requirement, cell.target_path or ""])
            writer.writerow(out)
        return buf.getvalue()

    def to_markdown(self, include_paths: bool = True) -> str:
        """Render a structured Markdown report with executive summary, domain table, property matrix, and matrix."""
        lines: list[str] = [
            "# Cross-Specification Metadata Crosswalk Report",
            "",
            f"- **Generated**: {self.generated_at}",
            f"- **Specifications ({len(self.specs)})**: " + ", ".join(f"`{s}`" for s in self.specs),
            f"- **Canonical IR Properties**: {len(self.rows)} across {len(self.domains)} domains",
            "",
            "## 1. Standards Coverage Summary",
            "",
            "| Specification | Label | Supported | Exact | Close | Broad | Narrow "
            "| Unmapped | Req | Rec | Practices | Weighted |",
            "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
        ]
        for s in self.spec_summaries:
            prac = f"{s.practices_score:.0%}" if s.practices_score is not None else "—"
            lines.append(
                f"| `{s.spec}` | {s.label} | {s.supported_count}/{s.total_properties} ({s.coverage_ratio:.0%}) "
                f"| {s.exact_count} | {s.close_count} | {s.broad_count} | {s.narrow_count} "
                f"| {s.unmapped_count} | {s.required_count} | {s.recommended_count} "
                f"| {prac} | **{s.weighted_score:.0%}** |"
            )

        lines.extend(
            [
                "",
                "## 2. Domain Coverage Matrix",
                "",
                "| Domain | Props | " + " | ".join(f"`{s}`" for s in self.specs) + " |",
                "| :--- | :---: | " + " | ".join(":---:" for _ in self.specs) + " |",
            ]
        )
        for d in self.domain_summaries:
            vals = [f"{d.spec_scores[s]:.0%} ({d.spec_supported[s]}/{d.property_count})" for s in self.specs]
            lines.append(f"| `{d.domain}` | {d.property_count} | " + " | ".join(vals) + " |")

        lines.extend(
            [
                "",
                "## 3. Property-by-Standard Crosswalk Matrix",
                "",
                "> **Legend**: `✓` exactMatch (1.0) · `≈` closeMatch (0.85) · `⊃` broadMatch (0.65) · "
                "`⊂` narrowMatch (0.50) · `—` unmapped (0.0) · **[REQ]** required · *(rec)* recommended",
                "",
            ]
        )

        rows_by_domain: dict[str, list[PropertyRow]] = defaultdict(list)
        for row in self.rows:
            rows_by_domain[row.domain].append(row)

        for domain in self.domains:
            dom_rows = rows_by_domain.get(domain, [])
            if not dom_rows:
                continue
            lines.extend(
                [
                    f"### Domain: `{domain}` ({len(dom_rows)} properties)",
                    "",
                    "| IR Property | Label | " + " | ".join(f"`{s}`" for s in self.specs) + " |",
                    "| :--- | :--- | " + " | ".join(":---" for _ in self.specs) + " |",
                ]
            )
            for row in dom_rows:
                cells_md: list[str] = []
                for spec in self.specs:
                    cell = row.cells[spec]
                    icon = _MD_MATCH_ICON[cell.match]
                    req = _MD_REQ_BADGE[cell.requirement]
                    if cell.match == "unmapped":
                        cells_md.append("—")
                    elif include_paths and cell.target_path:
                        safe_tp = cell.target_path.replace("|", "\\|")
                        cells_md.append(f"{icon} `{safe_tp}`{req}")
                    else:
                        cells_md.append(f"{icon}{req}")
                lines.append(f"| `{row.ir_path}` | {row.label} | " + " | ".join(cells_md) + " |")
            lines.append("")

        lines.extend(
            [
                "## 4. Pairwise Directed Compatibility Matrix",
                "",
                self.matrix.to_markdown(),
                "",
            ]
        )
        return "\n".join(lines)

    def to_html(self, title: str = "Data Artifex Crosswalk Explorer") -> str:
        """Render a self-contained interactive HTML explorer with zero external dependencies."""
        template = (TEMPLATES_DIR / "report.html").read_text(encoding="utf-8")
        payload = self.model_dump_json().replace("</", "<\\/")
        safe_title = html.escape(title)
        return template.replace("__TITLE__", safe_title).replace("__PAYLOAD__", payload)


def build_coverage_report(
    assessor: CompatibilityAssessor,
    specs: list[SpecRef | str],
    *,
    default_specs: list[str] | None = None,
    domains: list[str] | None = None,
    tier: Literal["all", "core", "extended"] = "all",
) -> CrosswalkCoverageReport:
    """Build an in-depth :class:`CrosswalkCoverageReport` across ``specs``."""
    registry = assessor.registry
    resolved_refs = [SpecRef.parse(s).resolved() for s in specs]
    resolved_labels = [str(r) for r in resolved_refs]
    resolved_maps = {str(r): registry.resolve_mappings(r) for r in resolved_refs}

    # Preserve canonical facet order, then append any extra spec-specific paths (e.g. rai.*)
    facet_lookup = {f.path: f for f in registry.facets}
    ordered_paths: list[str] = [f.path for f in registry.facets]
    seen_paths = set(ordered_paths)
    for mapping in resolved_maps.values():
        for path in mapping:
            if path not in seen_paths:
                ordered_paths.append(path)
                seen_paths.add(path)

    domain_filter = {d.strip().lower() for d in domains if d.strip()} if domains else None

    rows_by_domain: dict[str, list[PropertyRow]] = defaultdict(list)
    domain_order: list[str] = []
    seen_domains: set[str] = set()

    for path in ordered_paths:
        facet = facet_lookup.get(path)
        domain = facet.domain if facet else path.split(".", 1)[0]
        label = facet.label if facet else path.replace(".", " › ").replace("_", " ").title()
        row_tier: Literal["core", "extended"] = facet.tier if facet else "extended"
        if domain_filter and domain.lower() not in domain_filter:
            continue
        if tier != "all" and row_tier != tier:
            continue

        if domain not in seen_domains:
            domain_order.append(domain)
            seen_domains.add(domain)

        cells: dict[str, PropertySpecCell] = {}
        supported = 0
        exact = 0
        for spec_label in resolved_labels:
            rule = resolved_maps[spec_label].get(path)
            if rule is None:
                cells[spec_label] = PropertySpecCell(spec=spec_label)
            else:
                w = _MATCH_WEIGHT[rule.match]
                cells[spec_label] = PropertySpecCell(
                    spec=spec_label,
                    match=rule.match,
                    weight=w,
                    requirement=rule.requirement,
                    target_path=rule.target_path,
                    loss_note=rule.loss_note,
                )
                if rule.match != "unmapped":
                    supported += 1
                if rule.match == "exactMatch":
                    exact += 1

        cov_ratio = round(supported / len(resolved_labels), 4) if resolved_labels else 0.0
        rows_by_domain[domain].append(
            PropertyRow(
                ir_path=path,
                label=label,
                domain=domain,
                tier=row_tier,
                cells=cells,
                supported_count=supported,
                exact_count=exact,
                coverage_ratio=cov_ratio,
            )
        )

    rows = [row for dom in domain_order for row in rows_by_domain[dom]]

    spec_summaries: list[SpecCoverageSummary] = []
    total_props = len(rows)
    for ref, spec_label in zip(resolved_refs, resolved_labels, strict=True):
        doc = registry.get_spec_doc(ref.spec)
        counts: dict[MatchType, int] = {
            "exactMatch": 0,
            "closeMatch": 0,
            "broadMatch": 0,
            "narrowMatch": 0,
            "unmapped": 0,
        }
        req_count = 0
        rec_count = 0
        weight_sum = 0.0
        for row in rows:
            cell = row.cells[spec_label]
            counts[cell.match] += 1
            weight_sum += cell.weight
            if cell.match != "unmapped":
                if cell.requirement == "required":
                    req_count += 1
                elif cell.requirement == "recommended":
                    rec_count += 1
        supported_cnt = total_props - counts["unmapped"]
        prac_rows = rows_by_domain.get("practices", [])
        prac_score = (
            round(sum(r.cells[spec_label].weight for r in prac_rows) / len(prac_rows), 4) if prac_rows else None
        )
        spec_summaries.append(
            SpecCoverageSummary(
                spec=spec_label,
                label=doc.label,
                total_properties=total_props,
                supported_count=supported_cnt,
                exact_count=counts["exactMatch"],
                close_count=counts["closeMatch"],
                broad_count=counts["broadMatch"],
                narrow_count=counts["narrowMatch"],
                unmapped_count=counts["unmapped"],
                required_count=req_count,
                recommended_count=rec_count,
                coverage_ratio=round(supported_cnt / total_props, 4) if total_props else 0.0,
                weighted_score=round(weight_sum / total_props, 4) if total_props else 0.0,
                practices_score=prac_score,
            )
        )

    domain_summaries: list[DomainSummary] = []
    for dom in domain_order:
        dom_rows = rows_by_domain[dom]
        spec_scores: dict[str, float] = {}
        spec_supported: dict[str, int] = {}
        for spec_label in resolved_labels:
            w_sum = sum(r.cells[spec_label].weight for r in dom_rows)
            s_cnt = sum(1 for r in dom_rows if r.cells[spec_label].match != "unmapped")
            spec_scores[spec_label] = round(w_sum / len(dom_rows), 4) if dom_rows else 0.0
            spec_supported[spec_label] = s_cnt
        domain_summaries.append(
            DomainSummary(
                domain=dom,
                property_count=len(dom_rows),
                spec_scores=spec_scores,
                spec_supported=spec_supported,
            )
        )

    matrix = assessor.build_matrix(list(resolved_labels))

    return CrosswalkCoverageReport(
        specs=resolved_labels,
        default_specs=list(default_specs) if default_specs is not None else list(resolved_labels),
        domains=domain_order,
        spec_summaries=spec_summaries,
        domain_summaries=domain_summaries,
        rows=rows,
        matrix=matrix,
    )
