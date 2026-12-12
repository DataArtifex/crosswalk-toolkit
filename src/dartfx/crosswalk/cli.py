"""Command-line interface for dartfx-crosswalk (entrypoint: dartfx-xwalk)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Any, Literal

import typer
from rich.console import Console
from rich.table import Table

from dartfx.crosswalk.engine import CrosswalkEngine
from dartfx.crosswalk.spec import SpecRef

app = typer.Typer(
    name="dartfx-xwalk",
    help="Cross-specification metadata crosswalks, compatibility assessment, and matrix generator.",
    no_args_is_help=True,
)
console = Console()


def _serialize_output(output: Any, rdf_format: str = "turtle") -> str:
    if isinstance(output, str):
        return output
    if isinstance(output, dict):
        return json.dumps(output, indent=2, default=str)
    if hasattr(output, "serialize"):
        return str(output.serialize(format=rdf_format))
    if hasattr(output, "model_dump_json"):
        return str(output.model_dump_json(indent=2, by_alias=True, exclude_none=True))
    if hasattr(output, "to_xml_string"):
        return str(output.to_xml_string(pretty=True))
    return str(output)


@app.command("specs")
def list_specs() -> None:
    """List registered specifications, versions, profiles, readers, writers, and bridges."""
    engine = CrosswalkEngine()
    table = Table(title="Registered Specifications")
    table.add_column("Spec", style="cyan", no_wrap=True)
    table.add_column("Label")
    table.add_column("Versions")
    table.add_column("Profiles")
    table.add_column("Reader")
    table.add_column("Writer")

    readers = set(engine.list_readers())
    writers = set(engine.list_writers())
    for doc in engine.registry.list_specs():
        table.add_row(
            doc.spec,
            doc.label,
            ", ".join(doc.versions) or "—",
            ", ".join(doc.profiles.keys()) or "—",
            "yes" if doc.spec in readers else "—",
            "yes" if doc.spec in writers else "—",
        )
    console.print(table)
    if bridges := engine.list_bridges():
        console.print("\n[bold]Direct fast-path bridges:[/bold] " + ", ".join(f"{s} -> {t}" for s, t in bridges))


@app.command("detect")
def detect_cmd(
    input_path: Annotated[Path, typer.Argument(help="Input metadata file path")],
    as_json: Annotated[bool, typer.Option("--json", help="Emit structured JSON output")] = False,
) -> None:
    """Auto-detect the specification, version, and profile of a metadata file."""
    engine = CrosswalkEngine()
    try:
        ref = engine.detect_spec(input_path)
    except ValueError as err:
        console.print(f"[red]{err}[/red]")
        raise typer.Exit(code=1) from err

    if as_json:
        typer.echo(
            json.dumps(
                {"spec": ref.spec, "version": ref.version, "profile": ref.profile, "ref": str(ref)},
                indent=2,
            )
        )
    else:
        typer.echo(str(ref))


@app.command("convert")
def convert_cmd(
    input_path: Annotated[Path, typer.Argument(help="Input metadata file path")],
    to_spec: Annotated[str, typer.Option("--to", help="Target spec (e.g. dcat:ap-hvd, cdif, croissant@1.1)")],
    from_spec: Annotated[
        str | None, typer.Option("--from", help="Source spec (auto-detected from input if omitted)")
    ] = None,
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Output file path")] = None,
    report: Annotated[Path | None, typer.Option("--report", "-r", help="Optional JSON report output path")] = None,
    strategy: Annotated[
        Literal["auto", "ir", "direct"], typer.Option("--strategy", help="Conversion strategy")
    ] = "auto",
    rdf_format: Annotated[
        str, typer.Option("--rdf-format", help="RDF serialization (turtle, json-ld, xml)")
    ] = "turtle",
) -> None:
    """Convert a metadata artifact from one specification to another."""
    engine = CrosswalkEngine()
    convert_kwargs: dict[str, Any] = {}
    try:
        if SpecRef.parse(to_spec).spec == "cdif":
            convert_kwargs["format"] = rdf_format
        result = engine.convert(
            input_path, source_spec=from_spec, target_spec=to_spec, strategy=strategy, **convert_kwargs
        )
    except (FileNotFoundError, ValueError, ImportError) as err:
        console.print(f"[red]Error: {err}[/red]")
        raise typer.Exit(code=1) from err
    rendered = _serialize_output(result.output, rdf_format=rdf_format)

    if output:
        output.write_text(rendered, encoding="utf-8")
        console.print(f"[green]Wrote {to_spec} output to {output}[/green]")
    else:
        typer.echo(rendered)

    if report:
        report.write_text(result.report.to_json(), encoding="utf-8")
        console.print(f"[blue]Wrote compatibility report to {report}[/blue]")


@app.command("assess")
def assess_cmd(
    input_path: Annotated[Path | None, typer.Argument(help="Optional input file (omit for static spec check)")] = None,
    from_spec: Annotated[
        str | None, typer.Option("--from", help="Source spec[@version][:profile] (auto-detected if file given)")
    ] = None,
    to_spec: Annotated[str, typer.Option("--to", help="Target spec[@version][:profile]")] = "dcat:ap-hvd",
    fmt: Annotated[Literal["markdown", "json"], typer.Option("--format", "-f", help="Report format")] = "markdown",
) -> None:
    """Assess compatibility, loss, and target-profile gaps."""
    engine = CrosswalkEngine()
    try:
        if input_path is not None:
            rep = engine.assess_instance(input_path, source_spec=from_spec, target_spec=to_spec)
        else:
            if from_spec is None:
                raise typer.BadParameter("--from is required when no input file is provided.")
            rep = engine.assess_compatibility(source_spec=from_spec, target_spec=to_spec)
    except (FileNotFoundError, ValueError, ImportError) as err:
        console.print(f"[red]Error: {err}[/red]")
        raise typer.Exit(code=1) from err

    if fmt == "json":
        typer.echo(rep.to_json())
    else:
        typer.echo(rep.to_markdown())


def _build_matrix_table(mat: Any) -> Table:
    table = Table(title="Cross-Specification Compatibility Matrix")
    table.add_column("Source → Target", style="cyan", no_wrap=True)
    for spec in mat.specs:
        table.add_column(spec, justify="right", min_width=4)

    for src in mat.specs:
        row: list[str] = [src]
        for tgt in mat.specs:
            if src == tgt:
                row.append("[dim]100%[/dim]")
            else:
                cell = mat.get_cell(src, tgt)
                if cell is None:
                    row.append("[dim]—[/dim]")
                else:
                    pct = f"{cell.fidelity_score:.0%}"
                    if cell.fidelity_score >= 0.8:
                        row.append(f"[green]{pct}[/green]")
                    elif cell.fidelity_score >= 0.5:
                        row.append(f"[yellow]{pct}[/yellow]")
                    else:
                        row.append(f"[red]{pct}[/red]")
        table.add_row(*row)
    return table


_MATRIX_DEFAULT_FILENAMES: dict[str, str] = {
    "markdown": "crosswalk_matrix.md",
    "csv": "crosswalk_matrix.csv",
    "latex": "crosswalk_matrix.tex",
    "json": "crosswalk_matrix.json",
    "sssom": "crosswalk_matrix.sssom.tsv",
}

_REPORT_DEFAULT_FILENAMES: dict[str, str] = {
    "html": "crosswalk_report.html",
    "markdown": "crosswalk_report.md",
    "json": "crosswalk_report.json",
    "csv": "crosswalk_report.csv",
}


def _emit_formatted_output(
    rendered: str,
    *,
    fmt: str,
    kind: str,
    output: Path | None,
    default_filename: str,
) -> None:
    if output is not None and str(output) == "-":
        typer.echo(rendered)
        return
    target = output if output is not None else Path(default_filename)
    target.write_text(rendered, encoding="utf-8")
    console.print(f"[green]Wrote {fmt} {kind} to {target}[/green]")


@app.command("matrix")
def matrix_cmd(
    specs: Annotated[str | None, typer.Option("--specs", help="Comma-separated spec refs")] = None,
    all_versions: Annotated[
        bool,
        typer.Option("--all", help="Include all declared versions of every registered specification"),
    ] = False,
    fmt: Annotated[
        Literal["table", "markdown", "csv", "latex", "json", "sssom"],
        typer.Option("--format", "-f", help="Matrix export format (default: console table)"),
    ] = "table",
    output: Annotated[
        Path | None,
        typer.Option(
            "--output",
            "-o",
            help="Output file path (auto-named in current dir for non-table formats; use '-' for stdout)",
        ),
    ] = None,
) -> None:
    """Generate a pairwise cross-specification compatibility matrix or SSSOM mapping TSV."""
    engine = CrosswalkEngine()
    spec_list: list[str] | None = [s.strip() for s in specs.split(",") if s.strip()] if specs else None

    if fmt == "sssom":
        if spec_list is None and all_versions:
            spec_list = [
                f"{d.spec}@{ver}"
                for d in engine.registry.list_specs()
                for ver in (d.versions or [SpecRef.parse(d.spec).resolved().version or ""])
                if ver
            ]
        rendered = engine.assessor.export_sssom_tsv(spec_list)  # type: ignore[arg-type]
    else:
        mat = engine.generate_matrix(spec_list, include_all_versions=all_versions)  # type: ignore[arg-type]
        if fmt == "table":
            table = _build_matrix_table(mat)
            if output:
                rec_console = Console(record=True, no_color=True, width=160)
                rec_console.print(table)
                output.write_text(rec_console.export_text(), encoding="utf-8")
                console.print(f"[green]Wrote table matrix to {output}[/green]")
            else:
                console.print(table)
            return
        if fmt == "csv":
            rendered = mat.to_csv()
        elif fmt == "latex":
            rendered = mat.to_latex()
        elif fmt == "json":
            rendered = mat.to_json()
        else:
            rendered = mat.to_markdown()

    _emit_formatted_output(
        rendered,
        fmt=fmt,
        kind="matrix",
        output=output,
        default_filename=_MATRIX_DEFAULT_FILENAMES[fmt],
    )


_RICH_MATCH_BADGE: dict[str, str] = {
    "exactMatch": "[green]✓[/green]",
    "closeMatch": "[cyan]≈[/cyan]",
    "broadMatch": "[yellow]⊃[/yellow]",
    "narrowMatch": "[orange3]⊂[/orange3]",
    "unmapped": "[dim]·[/dim]",
}


def _build_report_tables(rep: Any) -> tuple[Table, Table]:
    prop_table = Table(title="Property-by-Standard Crosswalk Report")
    prop_table.add_column("Domain", style="magenta", no_wrap=True)
    prop_table.add_column("IR Property", style="cyan", no_wrap=True)
    for spec in rep.specs:
        prop_table.add_column(spec, justify="center", min_width=4)

    for row in rep.rows:
        cells: list[str] = [row.domain, row.ir_path]
        for spec in rep.specs:
            cell = row.cells[spec]
            badge = _RICH_MATCH_BADGE.get(cell.match, "[dim]·[/dim]")
            if cell.match != "unmapped" and cell.requirement == "required":
                badge = f"{badge}[bold red]![/bold red]"
            elif cell.match != "unmapped" and cell.requirement == "recommended":
                badge = f"{badge}[dim]*[/dim]"
            cells.append(badge)
        prop_table.add_row(*cells)

    sum_table = Table(title="Standards Coverage Summary")
    sum_table.add_column("Specification", style="cyan", no_wrap=True)
    sum_table.add_column("Supported", justify="right")
    sum_table.add_column("Exact", justify="right", style="green")
    sum_table.add_column("Partial", justify="right", style="yellow")
    sum_table.add_column("Unmapped", justify="right", style="dim")
    sum_table.add_column("Req", justify="right", style="red")
    sum_table.add_column("Practices", justify="right", style="magenta")
    sum_table.add_column("Weighted", justify="right", style="bold")
    for s in rep.spec_summaries:
        partial = s.close_count + s.broad_count + s.narrow_count
        prac = f"{s.practices_score:.0%}" if s.practices_score is not None else "—"
        sum_table.add_row(
            s.spec,
            f"{s.supported_count}/{s.total_properties} ({s.coverage_ratio:.0%})",
            str(s.exact_count),
            str(partial),
            str(s.unmapped_count),
            str(s.required_count),
            prac,
            f"{s.weighted_score:.0%}",
        )
    return prop_table, sum_table


@app.command("report")
def report_cmd(
    specs: Annotated[str | None, typer.Option("--specs", help="Comma-separated spec refs")] = None,
    all_versions: Annotated[
        bool,
        typer.Option("--all", help="Include all declared versions of every registered specification"),
    ] = False,
    domains: Annotated[
        str | None,
        typer.Option("--domains", help="Comma-separated IR domains to include (e.g. structure,codelists,practices)"),
    ] = None,
    tier: Annotated[
        Literal["all", "core", "extended"],
        typer.Option("--tier", help="Filter IR properties by tier (all, core, extended)"),
    ] = "all",
    fmt: Annotated[
        Literal["table", "html", "markdown", "json", "csv"],
        typer.Option("--format", "-f", help="Report format (default: console table; use 'html' for interactive)"),
    ] = "table",
    output: Annotated[
        Path | None,
        typer.Option(
            "--output",
            "-o",
            help="Output file path (auto-named in current dir for non-table formats; use '-' for stdout)",
        ),
    ] = None,
    title: Annotated[
        str,
        typer.Option("--title", help="Report title (used for HTML export)"),
    ] = "Data Artifex Crosswalk Explorer",
    no_paths: Annotated[
        bool,
        typer.Option("--no-paths", help="Omit native element paths in Markdown output for a more compact table"),
    ] = False,
) -> None:
    """Generate an in-depth property-by-standard crosswalk coverage report (table, html, markdown, json, csv)."""
    engine = CrosswalkEngine()
    spec_list: list[str] | None = [s.strip() for s in specs.split(",") if s.strip()] if specs else None
    domain_list: list[str] | None = [d.strip() for d in domains.split(",") if d.strip()] if domains else None
    rep = engine.generate_report(
        spec_list,  # type: ignore[arg-type]
        include_all_versions=all_versions,
        domains=domain_list,
        tier=tier,
    )

    if fmt == "table":
        prop_table, sum_table = _build_report_tables(rep)
        legend = (
            "[dim]Legend: [green]✓[/green] exact  [cyan]≈[/cyan] close  [yellow]⊃[/yellow] broad  "
            "[orange3]⊂[/orange3] narrow  · unmapped  [bold red]![/bold red] required  * recommended[/dim]"
        )
        if output:
            rec_console = Console(record=True, no_color=True, width=160)
            rec_console.print(prop_table)
            rec_console.print(sum_table)
            output.write_text(rec_console.export_text(), encoding="utf-8")
            console.print(f"[green]Wrote table report to {output}[/green]")
        else:
            console.print(prop_table)
            console.print(legend)
            console.print(sum_table)
        return

    if fmt == "html":
        rendered = rep.to_html(title=title)
    elif fmt == "json":
        rendered = rep.to_json()
    elif fmt == "csv":
        rendered = rep.to_csv()
    else:
        rendered = rep.to_markdown(include_paths=not no_paths)

    _emit_formatted_output(
        rendered,
        fmt=fmt,
        kind="report",
        output=output,
        default_filename=_REPORT_DEFAULT_FILENAMES[fmt],
    )


def _validate_one_file(args: tuple[str, str | None, str | None, bool, bool, bool, int]) -> tuple[str, str]:
    """Worker function for single-file and multiprocessing batch validation."""
    path_str, spec, profile, strict, include_profile, include_shacl, max_issues = args
    engine = CrosswalkEngine()
    rep = engine.validate(
        Path(path_str),
        spec=spec,
        profile=profile,
        strict=strict,
        include_profile=include_profile,
        include_shacl=include_shacl,
        max_issues=max_issues,
    )
    return path_str, rep.model_dump_json()


@app.command("validate")
def validate_cmd(
    paths: Annotated[list[Path], typer.Argument(help="One or more metadata files to validate.")],
    spec: Annotated[
        str | None,
        typer.Option("--spec", "-s", help="Specification ref (auto-detected if omitted)."),
    ] = None,
    profile: Annotated[
        str | None,
        typer.Option("--profile", "-p", help="Profile identifier (overrides any profile in --spec)."),
    ] = None,
    strict: Annotated[
        bool,
        typer.Option("--strict", help="Treat warnings as errors for valid / profile_conforms."),
    ] = False,
    no_profile: Annotated[
        bool,
        typer.Option("--no-profile", help="Run Level 1 schema validation only (skip Level 2 profile rules)."),
    ] = False,
    no_shacl: Annotated[
        bool,
        typer.Option("--no-shacl", help="Skip pySHACL validation where supported."),
    ] = False,
    max_issues: Annotated[
        int,
        typer.Option("--max-issues", help="Maximum number of issues returned per report."),
    ] = 200,
    fmt: Annotated[
        Literal["markdown", "json"],
        typer.Option("--format", "-f", help="Report output format: markdown (default) or json."),
    ] = "markdown",
    workers: Annotated[
        int,
        typer.Option("--workers", "-w", min=1, help="Number of parallel worker processes for batch validation."),
    ] = 1,
) -> None:
    """Validate one or more metadata files against schema and profile rules."""
    from concurrent.futures import ProcessPoolExecutor

    from dartfx.utils.validation import MultiSpecValidationReport, ValidationReport

    include_profile = not no_profile
    include_shacl = not no_shacl

    missing = [str(p) for p in paths if not p.is_file()]
    if missing:
        console.print(f"[red]File(s) not found: {', '.join(missing)}[/red]")
        raise typer.Exit(code=1)

    tasks = [(str(p), spec, profile, strict, include_profile, include_shacl, max_issues) for p in paths]

    reports: dict[str, ValidationReport] = {}
    try:
        if workers > 1 and len(tasks) > 1:
            with ProcessPoolExecutor(max_workers=min(workers, len(tasks))) as pool:
                for path_str, payload_json in pool.map(_validate_one_file, tasks):
                    reports[path_str] = ValidationReport.model_validate_json(payload_json)
        else:
            for t in tasks:
                path_str, payload_json = _validate_one_file(t)
                reports[path_str] = ValidationReport.model_validate_json(payload_json)
    except (ValueError, ImportError) as err:
        console.print(f"[red]Validation error: {err}[/red]")
        raise typer.Exit(code=1) from err

    if len(reports) == 1:
        single = next(iter(reports.values()))
        typer.echo(single.to_json() if fmt == "json" else single.to_markdown())
        has_failure = not single.summary.valid or (single.summary.profile_conforms is False)
    else:
        multi = MultiSpecValidationReport(subject=f"{len(reports)} files", reports=reports)
        typer.echo(multi.to_json() if fmt == "json" else multi.to_markdown())
        has_failure = any((not r.summary.valid) or (r.summary.profile_conforms is False) for r in reports.values())

    if has_failure:
        raise typer.Exit(code=1)
