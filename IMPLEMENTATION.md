# Crosswalk Toolkit Implementation

## Architecture

`dartfx-crosswalk` sits at **Layer 2** of the Data Artifex dependency hierarchy:

- **Layer 0**: `rdf-toolkit`, `dartfx-utils`
- **Layer 1 (Pure Specification Toolkits)**: `ddi-toolkit`, `dcat-toolkit`, `cdif-toolkit`, `croissant-toolkit`, `fairschema-toolkit` (zero cross-spec imports)
- **Layer 2 (`crosswalk-toolkit`)**: `FairMetadataIR` + `SpecReader` / `SpecWriter` + `DirectBridge` + `MappingRegistry` + `CompatibilityAssessor` + `CrosswalkEngine` + `detect_spec`
- **Layer 3 (Platform Toolkits & APIs)**: `socrata-toolkit`, `nada-toolkit`, `dartfx-fairproxy-api`, `fairschema-editor`

## Key Modules

- `spec.py`: `SpecRef` parser (`spec[@version][:profile]`), alias resolution, and default versions (`ddi-c@2.6`, `ddi-l@4.0`, `croissant@1.1`, `dcat@3.0`, `cdif@2.0`, `fairschema@1.0`, `ddi-cdi@1.0`).
- `sniff.py`: `detect_spec()` heuristic specification, version, and profile sniffer for files, strings, dicts, and Python models (`codeBookType`, `DatasetSchema`, `SocrataDataset`, `rdflib.Graph`), including fallback detection for IHSN NADA / World Bank metadata JSON (`nada@5.0`).
- `ir/models.py`: 10-facet `FairMetadataIR` Pydantic v2 superset model (`identification`, `descriptive`, `agents`, `coverage`, `access_and_rights`, `distributions`, `structure`, `codelists`, `methodology`, `provenance`), `populated_paths()`, and `allocate_variables_per_file()` water-filling budgeting.
- `mappings/*.yaml` & `registry.py`: Declarative SKOS-aligned mapping rules (`exactMatch`, `closeMatch`, `broadMatch`, `narrowMatch`, `unmapped`) with `since_version` / `until_version`, `version_overrides`, and composite `profiles` resolution.
- `assess.py`: `CompatibilityAssessor` producing `CrosswalkReport` (`lost`, `degraded`, `missing_required`, `missing_recommended`, `fidelity_score`), `CompatibilityMatrix` (Markdown, CSV, LaTeX, JSON), and SSSOM TSV export.
- `readers/` & `writers/`: Hub-and-spoke readers and writers for `ddi-c` (`2.6` / `2.5` / `1.2.2`), `ddi-l` (`DdiLifecycleWriter` for `4.0` / `3.3` via `FairMetadataIR`), `ddi-cdi` (`DdiCdiWriter` for `1.0` via `FairMetadataIR`), `dcat` (`dataset_uri` catalog selection, safe HVD URI/literal handling), `cdif` (`discovery` / `data_description` / `complete`), `croissant` (`1.1` / `1.0`, code-list & RAI round-trip), and `fairschema` (`#/$defs/` `$ref` resolution, `file_id` filter, multi-file collision disambiguation).
- `bridges/ddi.py`: Direct fast-path bridges (`ddi-c -> ddi-l`, `ddi-c -> ddi-cdi`, `fairschema -> ddi-l`, `fairschema -> ddi-cdi`).
- `engine.py`: `CrosswalkEngine` with `detect_spec()`, `read()`, `write()`, `convert()`, `assess()`, `assess_compatibility()`, `assess_instance()`, `generate_matrix()`, and `importlib.metadata.entry_points` discovery (`dartfx.crosswalk.readers`, `dartfx.crosswalk.writers`, `dartfx.crosswalk.mappings`).
- `cli.py`: Typer CLI registered as `dartfx-xwalk` (`specs`, `detect`, `convert`, `assess`, `matrix`) with optional `--from` auto-sniffing and `--rdf-format` support.

## Validation Dispatchers (`src/dartfx/crosswalk/validators/`)

- `SpecValidator` ABC in `base.py` defines the unified validation contract returning `dartfx.utils.validation.ValidationReport`.
- Seven built-in dispatchers delegate directly to each toolkit's native validator (`dcat`, `cdif`, `croissant`, `ddi-c`, `ddi-l`, `ddi-cdi`, `fairschema`).
- `CrosswalkEngine.validate()` auto-detects `spec` when omitted and inherits `profile` from `SpecRef` unless overridden.
- `dartfx-xwalk validate` supports single-file and multiprocessing batch (`--workers N` via `ProcessPoolExecutor`) validation.
