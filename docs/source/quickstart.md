# Quickstart

## Installation

Install the lightweight core engine (IR, mapping registry, assessor, matrix generator, and CLI):

```bash
uv pip install dartfx-crosswalk
```

Install with all built-in specification toolkits:

```bash
uv pip install "dartfx-crosswalk[all]"
```

Or install only the extras you need (`ddi`, `dcat`, `cdif`, `croissant`, `fairschema`):

```bash
uv pip install "dartfx-crosswalk[ddi,dcat,croissant]"
```

## Converting Metadata

```python
from dartfx.crosswalk import CrosswalkEngine, detect_spec

# Auto-detect specification, version, and profile from a file, string, dict, or model object
spec_ref = detect_spec("study.xml")  # SpecRef(spec='ddi-c', version='2.5')

engine = CrosswalkEngine()

# Convert a DDI-Codebook 2.5 XML file into MLCommons Croissant 1.1 JSON-LD
# (source_spec is optional and auto-detected when omitted)
result = engine.convert("study.xml", target_spec="croissant@1.1")

croissant_payload = result.output
print(f"Fidelity score: {result.report.fidelity_score:.2f}")
print(result.report.to_markdown())
```

## Reading & Writing via the IR

You can inspect or enrich the intermediate `FairMetadataIR` between reading and writing:

```python
from dartfx.crosswalk import CrosswalkEngine

engine = CrosswalkEngine()

ir = engine.read("study.xml", "ddi-c@2.5")
ir.access_and_rights.applicable_legislation.append(
    "http://data.europa.eu/eli/reg_impl/2023/138/oj"
)

dcat_graph = engine.write(ir, "dcat:ap-hvd")
print(dcat_graph.serialize(format="turtle"))
```

## Assessing Compatibility

Run a **static** (schema-level) or **instance-level** compatibility check without writing output:

```python
# Static assessment between two specs/profiles
static_report = engine.assess("ddi-c@2.5", "croissant@1.1")

# Instance assessment against a real dataset
instance_report = engine.assess_instance("study.xml", "ddi-c@2.5", "dcat:ap-hvd")
for item in instance_report.missing_required:
    print("Missing required:", item.ir_path, "-", item.note)
```

## Generating Compatibility Matrices

```python
matrix = engine.generate_matrix(
    [
        "ddi-c@2.5",
        "dcat:us",
        "dcat:ap-hvd",
        "cdif:complete",
        "croissant@1.0",
        "croissant@1.1",
        "fairschema",
    ]
)

print(matrix.to_markdown())
csv_table = matrix.to_csv()
latex_table = matrix.to_latex()
sssom_tsv = engine.assessor.export_sssom_tsv()
```
