# Crosswalk Toolkit Implementation

## Architecture

`dartfx-crosswalk` sits at **Layer 2** of the Data Artifex dependency hierarchy:

- **Layer 0**: `rdf-toolkit`, `dartfx-utils`
- **Layer 1 (Pure Specification Toolkits)**: `ddi-toolkit`, `dcat-toolkit`, `cdif-toolkit`, `croissant-toolkit`, `fairschema-toolkit` (zero cross-spec imports)
- **Layer 2 (`crosswalk-toolkit`)**: `FairMetadataIR` + `SpecReader` / `SpecWriter` + `DirectBridge` + `MappingRegistry` + `CompatibilityAssessor` + `CrosswalkEngine`
- **Layer 3 (Platform Toolkits & APIs)**: `socrata-toolkit`, `nada-toolkit`, `dartfx-fairproxy-api`, `fairschema-editor`

## Key Modules

- `spec.py`: `SpecRef` parser (`spec[@version][:profile]`) and alias resolution.
- `ir/models.py`: 10-facet `FairMetadataIR` Pydantic v2 superset model (`identification`, `descriptive`, `agents`, `coverage`, `access_and_rights`, `distributions`, `structure`, `codelists`, `methodology`, `provenance`), `populated_paths()`, and `allocate_variables_per_file()` water-filling budgeting.
- `mappings/*.yaml` & `registry.py`: Declarative SKOS-aligned mapping rules (`exactMatch`, `closeMatch`, `broadMatch`, `narrowMatch`, `unmapped`) with `version_overrides` and `profiles` overrides.
- `assess.py`: `CompatibilityAssessor` producing `CrosswalkReport` (`lost`, `degraded`, `missing_required`, `missing_recommended`, `fidelity_score`), `CompatibilityMatrix` (Markdown, LaTeX, JSON), and SSSOM TSV export.
- `readers/` & `writers/`: Hub-and-spoke readers and writers for `ddi-c`, `dcat`, `cdif`, `croissant` (`1.0` and `1.1`), and `fairschema`.
- `bridges/ddi.py`: Direct fast-path bridges (`ddi-c -> ddi-l`, `ddi-c -> ddi-cdi`, `fairschema -> ddi-l`, `fairschema -> ddi-cdi`).
- `engine.py`: `CrosswalkEngine` with `convert()`, `assess_compatibility()`, `assess_instance()`, `generate_matrix()`, and `importlib.metadata.entry_points` discovery (`dartfx.crosswalk.readers`, `dartfx.crosswalk.mappings`).
- `cli.py`: Typer CLI registered as `dartfx-xwalk`.
