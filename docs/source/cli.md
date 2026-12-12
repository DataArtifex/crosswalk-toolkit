# Command Line Interface (`dartfx-xwalk`)

`dartfx-crosswalk` provides the `dartfx-xwalk` CLI (powered by Typer and Rich).

## Commands

### `dartfx-xwalk specs`

List all registered specifications, supported versions, profiles, readers, writers, and discovered plugins:

```bash
dartfx-xwalk specs
```

### `dartfx-xwalk detect`

Auto-detect the specification, version, and profile of a metadata file:

```bash
dartfx-xwalk detect study.xml
dartfx-xwalk detect study.croissant.jsonld --json
```

### `dartfx-xwalk convert`

Convert a metadata file from one specification to another and optionally write the compatibility report. `--from` is optional and auto-detected from the input file when omitted:

```bash
dartfx-xwalk convert study.xml \
  --to croissant@1.1 \
  -o study.croissant.jsonld \
  -r report.json
```

Options:
- `--from` / `-f`: Optional source `SpecRef` override (auto-detected if omitted).
- `--to` / `-t`: Target `SpecRef` (e.g., `croissant@1.1`, `dcat:ap-hvd`, `cdif:complete`, `ddi-l@3.3`).
- `--output` / `-o`: Output file path (prints to stdout if omitted).
- `--report` / `-r`: Optional path to save the JSON `CrosswalkReport`.

### `dartfx-xwalk assess`

Assess static or instance-level compatibility without writing converted output:

```bash
# Instance-level assessment against DCAT-AP HVD (--from auto-detected from study.xml)
dartfx-xwalk assess study.xml --to dcat:ap-hvd --format markdown

# Static schema-level assessment (--from required when no input file is passed)
dartfx-xwalk assess --from ddi-c@2.5 --to croissant@1.1 --format json
```

### `dartfx-xwalk matrix`

Generate a pairwise compatibility matrix across multiple specifications/profiles (renders a color-coded console `table` by default; non-table formats `markdown`, `csv`, `latex`, `json`, and `sssom` automatically write to `crosswalk_matrix.<ext>` in the current directory unless `-o` specifies a custom path or `-o -` streams to stdout):

```bash
# Color-coded console table (default: one default version per spec)
dartfx-xwalk matrix

# Expand all declared versions of every registered spec (e.g. ddi-l@3.3 & 4.0, croissant@1.0 & 1.1)
dartfx-xwalk matrix --all

# Custom spec/profile subset
dartfx-xwalk matrix --specs ddi-c,dcat:ap-hvd,cdif:complete,croissant@1.0,croissant@1.1,fairschema

# Markdown or CSV export
dartfx-xwalk matrix --specs ddi-c,dcat:ap-hvd,croissant@1.1 --format markdown
dartfx-xwalk matrix --specs ddi-c,dcat:ap-hvd,croissant@1.1 --format csv -o matrix.csv

# LaTeX table for papers/reports
dartfx-xwalk matrix --specs ddi-c,dcat:ap-hvd,croissant@1.1 --format latex

# SSSOM TSV export
dartfx-xwalk matrix --specs ddi-c,dcat,croissant@1.1 --format sssom -o crosswalk.sssom.tsv
```

### `dartfx-xwalk report`

Generate an in-depth property-by-standard crosswalk report with every IR property flagged by SKOS match quality, requirement level, and native element path (renders a color-coded console `table` + coverage summary by default; also supports interactive `html`, `markdown`, `csv`, and `json`):

```bash
# Color-coded console Property x Standard table + coverage summary
dartfx-xwalk report

# Interactive offline HTML explorer with filters, heatmaps, and pairwise diff drawer
dartfx-xwalk report --format html -o crosswalk_report.html

# Include all declared versions across every registered standard
dartfx-xwalk report --all --format html -o crosswalk_all_versions.html

# Filter to specific IR domains (e.g. structure, codelists, statistics)
dartfx-xwalk report --domains structure,codelists,statistics --format markdown -o structure.md

# Wide-format CSV or structured JSON export
dartfx-xwalk report --specs ddi-c@2.6,dcat:ap-hvd,croissant@1.1,fairschema --format csv -o crosswalk.csv
dartfx-xwalk report --format json -o crosswalk.json
```

### `dartfx-xwalk report`

Generate an in-depth **Property × Standard** crosswalk coverage report flagging every canonical IR property's match quality, requirement level, and native element path across standards (`table` by default; non-table formats `html`, `markdown`, `csv`, and `json` automatically write to `crosswalk_report.<ext>` in the current directory unless `-o` specifies a custom path or `-o -` streams to stdout):

```bash
# Color-coded console table + standards coverage summary
dartfx-xwalk report

# Standalone interactive HTML explorer (auto-writes ./crosswalk_report.html)
dartfx-xwalk report --format html

# Include all declared specification versions (custom output path)
dartfx-xwalk report --all --format html -o crosswalk_all_versions.html

# Focus on specific IR domains (auto-writes ./crosswalk_report.md or ./crosswalk_report.csv)
dartfx-xwalk report --specs ddi-c@2.6,ddi-l@4.0,croissant@1.1,fairschema \
  --domains structure,codelists --format markdown

dartfx-xwalk report --format csv
dartfx-xwalk report --format json -o -   # Stream JSON to stdout
```

Options:
- `--specs`: Comma-separated `SpecRef` list (defaults to all registered specs at their default version).
- `--all`: Expand all declared versions of every registered specification.
- `--domains`: Optional comma-separated IR domains to include (e.g., `identification,structure,questions,practices`).
- `--tier`: Filter IR properties by tier (`all`, `core`, `extended`).
- `--format` / `-f`: Output format (`table`, `html`, `markdown`, `json`, `csv`).
- `--title`: Custom title for the HTML explorer.
- `--paths` / `--no-paths`: Include or omit native element paths in Markdown cells.
- `--output` / `-o`: Custom output file path (defaults to `./crosswalk_report.<ext>` for non-table formats; pass `-` to print to stdout).

## `validate`

Validate one or more metadata files against Level 1 (`schema`) and Level 2 (`profile`) rules using the unified `dartfx.utils.validation.ValidationReport` format.

```bash
dartfx-xwalk validate <paths...> [OPTIONS]
```

Options:
- `--spec, -s`: Specification reference (auto-detected if omitted).
- `--profile, -p`: Profile override (e.g. `ap-hvd`, `cessda`, `rai`, `recommended`).
- `--strict`: Treat warnings as errors for `valid` / `profile_conforms`.
- `--no-profile`: Run Level 1 schema checks only.
- `--no-shacl`: Skip pySHACL validation where supported.
- `--max-issues`: Maximum number of issues emitted per report (default: `200`).
- `--format, -f`: `markdown` (default) or `json`.
- `--workers, -w`: Parallel worker processes for batch validation (default: `1`).
