# Crosswalk Toolkit (`dartfx-crosswalk`)

Hub-and-spoke metadata crosswalk engine, canonical Intermediate Representation (`FairMetadataIR`), declarative mapping registry, and computable compatibility/loss assessor for the Data Artifex ecosystem.

## Installation

```bash
# Core engine + compatibility assessor + CLI (no heavy spec dependencies)
pip install dartfx-crosswalk

# With all built-in specification toolkits
pip install "dartfx-crosswalk[all]"

# Selective extras
pip install "dartfx-crosswalk[ddi,dcat,croissant]"
```

## Supported Specifications & Profiles

| Spec ID | Specification | Versions | Profiles |
| :--- | :--- | :--- | :--- |
| `ddi-c` | DDI-Codebook | `1.2.2`, `2.5`, `2.6` | — |
| `ddi-l` | DDI-Lifecycle | `3.3`, `4.0` | — |
| `ddi-cdi` | DDI-CDI | `1.0` | — |
| `dcat` | W3C DCAT-3 | `3.0` | `us`, `w3c`, `ap`, `ap-hvd` |
| `cdif` | CDIF 2.0 | `2.0` | `discovery`, `data_description`, `complete` |
| `croissant` | MLCommons Croissant | `1.0`, `1.1` | — |
| `fairschema` | FAIR Data JSON Schema | `1.0` | — |

## Python Usage

```python
from dartfx.crosswalk import CrosswalkEngine

engine = CrosswalkEngine()

# Convert DDI-Codebook XML -> Croissant 1.1 with loss/gap report
result = engine.convert("study.xml", source_spec="ddi-c@2.5", target_spec="croissant@1.1")
croissant_jsonld = result.output
print(result.report.to_markdown())

# Assess compatibility against DCAT-AP HVD
gap_report = engine.assess_instance("study.xml", source_spec="ddi-c", target_spec="dcat:ap-hvd")
print("Missing required:", [d.ir_path for d in gap_report.missing_required])

# Generate pairwise compatibility matrix
matrix = engine.generate_matrix(["ddi-c@2.5", "dcat:ap-hvd", "cdif", "croissant@1.0", "croissant@1.1", "fairschema"])
print(matrix.to_markdown())
```

## CLI (`dartfx-xwalk`)

```bash
dartfx-xwalk specs
dartfx-xwalk convert study.xml --from ddi-c --to croissant@1.1 -o study.croissant.jsonld -r report.json
dartfx-xwalk assess study.xml --from ddi-c --to dcat:ap-hvd --format markdown
dartfx-xwalk matrix --specs ddi-c,dcat:ap-hvd,cdif,croissant@1.0,croissant@1.1,fairschema --format latex
```
