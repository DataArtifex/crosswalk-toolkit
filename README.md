# dartfx-crosswalk

[![Development Status](https://img.shields.io/badge/status-beta-blue.svg)](https://github.com/DataArtifex/crosswalk-toolkit)
[![Documentation](https://img.shields.io/badge/docs-blue)](https://www.dataartifex.org/crosswalk-toolkit/)
[![Ask DeepWiki](https://img.shields.io/badge/Ask%20DeepWiki-AI%20Docs-5C54E5)](https://deepwiki.com/DataArtifex/crosswalk-toolkit)
[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![Package Status](https://img.shields.io/badge/PyPI-not%20published-lightgrey)](https://github.com/DataArtifex/crosswalk-toolkit)
[![CI](https://github.com/DataArtifex/crosswalk-toolkit/actions/workflows/test.yml/badge.svg)](https://github.com/DataArtifex/crosswalk-toolkit/actions/workflows/test.yml)
[![Code style: Ruff](https://img.shields.io/badge/code%20style-ruff-261230.svg?logo=ruff&logoColor=D7FF64)](https://github.com/astral-sh/ruff)
[![pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit)](https://github.com/pre-commit/pre-commit)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE.txt)
[![Contributor Covenant](https://img.shields.io/badge/Contributor%20Covenant-2.1-4baaaa.svg)](CODE_OF_CONDUCT.md)

**This project is currently in beta. APIs may evolve as features are added.**

## Overview

`dartfx-crosswalk` is the hub-and-spoke metadata crosswalk engine for the Data Artifex ecosystem. It converts dataset metadata across heterogeneous FAIR specifications while computing machine-readable **fidelity scores**, **information-loss diagnostics**, and **profile-aware compliance gaps**.

It provides:
- **Canonical Intermediate Representation (`FairMetadataIR`)**: A 10-facet Pydantic v2 hub model (`identification`, `descriptive`, `agents`, `coverage`, `access_and_rights`, `methodology`, `distributions`, `structure`, `codelists`, `provenance`) with multilingual (`I18nText`) support.
- **Version & Profile Addressing (`SpecRef`)**: Address any specification, version, and profile (including composite profiles) with a compact syntax such as `ddi-c@2.5`, `croissant@1.1`, `dcat:ap-hvd`, or `cdif@2.0:discovery,data_description`.
- **Declarative Mapping Registry**: YAML-backed mappings per specification supporting SKOS/SSSOM match predicates (`exactMatch`, `closeMatch`, `narrowMatch`, `broadMatch`, `unmapped`), version ranges (`since_version` / `until_version`), and profile overrides.
- **Computable Compatibility & Matrix Engine**: Assess static or instance-level conversion fidelity and export pairwise compatibility matrices to Markdown, CSV, JSON, LaTeX, or SSSOM TSV.
- **High-Fidelity Direct Bridges**: Fast-path bridges (`ddi-c -> ddi-l`, `ddi-c -> ddi-cdi`, `fairschema -> ddi-l`, `fairschema -> ddi-cdi`) alongside the hub-and-spoke readers/writers.
- **Entry-Point Plugin Architecture**: Third-party and platform toolkits (such as `dartfx-socrata`) register readers, writers, and YAML mappings via Python `importlib.metadata` entry points with zero circular dependencies.
- **Typer CLI (`dartfx-xwalk`)**: Convert, assess, inspect specs, and generate compatibility matrices from the command line.

## Supported Specifications & Profiles

| Spec ID | Specification | Versions | Profiles | Direction |
| :--- | :--- | :--- | :--- | :--- |
| `ddi-c` | DDI-Codebook | `1.2.2`, `2.5`, `2.6` *(default)* | — | Read / Write |
| `ddi-l` | DDI-Lifecycle | `3.3`, `4.0` *(default)* | — | Read / Write + Direct bridge (`ddi-c`, `fairschema`) |
| `ddi-cdi` | DDI-CDI | `1.0` | — | Write + Direct bridge (`ddi-c`, `fairschema`) |
| `dcat` | W3C DCAT-3 | `3.0` | `us`, `w3c`, `ap`, `ap-hvd` | Read / Write |
| `cdif` | CDIF 2.0 | `2.0` | `discovery`, `data_description`, `complete` | Read / Write |
| `croissant` | MLCommons Croissant | `1.0`, `1.1` *(default)* | — | Read / Write |
| `fairschema` | FAIR Data JSON Schema | `1.0` | — | Read / Write |
| `socrata` *(plugin)* | Socrata SODA / View API | `2.1` | — | Read (via `dartfx-socrata`) |
| `nada` *(plugin)* | IHSN NADA / World Bank Metadata JSON | `5.0` | — | Read (via `dartfx-nada`) |

## Installation

This project recommends using [uv](https://github.com/astral-sh/uv) for fast and reliable Python package management.

```bash
# Core engine + compatibility assessor + CLI (lightweight, no spec toolkits required)
uv pip install dartfx-crosswalk

# Install with all built-in specification toolkits
uv pip install "dartfx-crosswalk[all]"

# Or install selective extras
uv pip install "dartfx-crosswalk[ddi,dcat,croissant]"
```

For local development with `uv`:

```bash
uv sync --all-groups --all-extras
```

## Quickstart

### Python API

```python
from dartfx.crosswalk import CrosswalkEngine, detect_spec

engine = CrosswalkEngine()

# 1. Auto-detect format and convert DDI-Codebook XML -> Croissant 1.1
detected = detect_spec("study.xml")  # e.g. SpecRef(spec='ddi-c', version='2.5')
result = engine.convert("study.xml", target_spec="croissant@1.1")
croissant_jsonld = result.output
print(result.report.to_markdown())

# 2. Assess instance-level compatibility against DCAT-AP HVD
gap_report = engine.assess_instance("study.xml", target_spec="dcat:ap-hvd")
print("Missing required:", [d.ir_path for d in gap_report.missing_required])

# 3. Generate a pairwise compatibility matrix (Markdown, CSV, JSON, LaTeX, or SSSOM)
matrix = engine.generate_matrix(
    ["ddi-c@2.6", "dcat:ap-hvd", "cdif:complete", "croissant@1.0", "croissant@1.1", "fairschema"]
)
print(matrix.to_markdown())

# 4. Generate an in-depth Property × Standard crosswalk report (HTML, Markdown, CSV, JSON)
report = engine.generate_report(["ddi-c@2.6", "ddi-l@4.0", "dcat:ap-hvd", "croissant@1.1", "fairschema"])
Path("crosswalk_explorer.html").write_text(report.to_html(), encoding="utf-8")
```

### Command Line (`dartfx-xwalk`)

```bash
# List available specifications, versions, profiles, and plugins
dartfx-xwalk specs

# Auto-detect a metadata file's specification, version, and profile
dartfx-xwalk detect study.xml

# Convert a file (auto-detecting --from) to Croissant 1.1 JSON-LD and save the fidelity report
dartfx-xwalk convert study.xml --to croissant@1.1 -o study.croissant.jsonld -r report.json

# Assess compatibility without writing converted output (--from auto-detected from file)
dartfx-xwalk assess study.xml --to dcat:ap-hvd --format markdown

# Export a pairwise compatibility matrix (console table by default; --all for all versions)
dartfx-xwalk matrix --all
dartfx-xwalk matrix --specs ddi-c,dcat:ap-hvd,cdif,croissant@1.0,croissant@1.1,fairschema --format latex

# Generate an in-depth Property × Standard crosswalk report (table, html, markdown, csv, json)
dartfx-xwalk report --format html -o crosswalk_explorer.html
```

## Plugin Entry Points

External packages can register custom specifications with `CrosswalkEngine` via `pyproject.toml` entry points:

```toml
[project.entry-points."dartfx.crosswalk.readers"]
my_spec = "my_package.crosswalk:MySpecReader"

[project.entry-points."dartfx.crosswalk.writers"]
my_spec = "my_package.crosswalk:MySpecWriter"

[project.entry-points."dartfx.crosswalk.mappings"]
my_spec = "my_package.crosswalk:get_my_spec_mapping_path"
```

## Development

```bash
# Run tests
uv run pytest

# Lint and format
uv run ruff check src tests
uv run ruff format --check src tests

# Type check
uv run pyrefly check src tests

# Build Sphinx documentation
hatch run docs:build
```

## Contributing

Contributions are welcome! Please see [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## Artifact Validation (`CrosswalkEngine.validate()` & `dartfx-xwalk validate`)

In addition to mapping fidelity assessment (`assess`), `crosswalk-toolkit` dispatches two-level artifact validation (`schema` + `profile`) directly to the underlying toolkits and returns a unified `dartfx.utils.validation.ValidationReport` (JSON or Markdown):

```bash
dartfx-xwalk validate dataset.ttl --spec dcat:ap-hvd --format markdown
dartfx-xwalk validate study.xml --profile cessda --strict --format json
dartfx-xwalk validate dir/*.xml --workers 4 --format markdown
```

```python
from dartfx.crosswalk import CrosswalkEngine

engine = CrosswalkEngine()
report = engine.validate("dataset.ttl", spec="dcat:ap-hvd")
print(report.to_markdown())
```
