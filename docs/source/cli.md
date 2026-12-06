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

Generate a pairwise compatibility matrix across multiple specifications/profiles (renders a color-coded console `table` by default; also supports `markdown`, `csv`, `latex`, `json`, and `sssom`):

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
