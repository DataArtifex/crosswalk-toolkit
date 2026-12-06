# Command Line Interface (`dartfx-xwalk`)

`dartfx-crosswalk` provides the `dartfx-xwalk` CLI (powered by Typer and Rich).

## Commands

### `dartfx-xwalk specs`

List all registered specifications, supported versions, profiles, readers, writers, and discovered plugins:

```bash
dartfx-xwalk specs
```

### `dartfx-xwalk convert`

Convert a metadata file from one specification to another and optionally write the compatibility report:

```bash
dartfx-xwalk convert study.xml \
  --from ddi-c@2.5 \
  --to croissant@1.1 \
  -o study.croissant.jsonld \
  -r report.json
```

Options:
- `--from` / `-f`: Source `SpecRef` (e.g., `ddi-c@2.5`, `dcat`, `croissant@1.0`, `fairschema`).
- `--to` / `-t`: Target `SpecRef` (e.g., `croissant@1.1`, `dcat:ap-hvd`, `cdif:complete`, `ddi-l@3.3`).
- `--output` / `-o`: Output file path (prints to stdout if omitted).
- `--report` / `-r`: Optional path to save the JSON `CrosswalkReport`.

### `dartfx-xwalk assess`

Assess static or instance-level compatibility without writing converted output:

```bash
# Instance-level assessment against DCAT-AP HVD
dartfx-xwalk assess study.xml --from ddi-c@2.5 --to dcat:ap-hvd --format markdown

# Static schema-level assessment
dartfx-xwalk assess --from ddi-c@2.5 --to croissant@1.1 --format json
```

### `dartfx-xwalk matrix`

Generate a pairwise compatibility matrix across multiple specifications/profiles:

```bash
# Markdown table
dartfx-xwalk matrix --specs ddi-c,dcat:ap-hvd,cdif:complete,croissant@1.0,croissant@1.1,fairschema

# LaTeX table for papers/reports
dartfx-xwalk matrix --specs ddi-c,dcat:ap-hvd,croissant@1.1 --format latex

# SSSOM TSV export
dartfx-xwalk matrix --specs ddi-c,dcat,croissant@1.1 --format sssom -o crosswalk.sssom.tsv
```
