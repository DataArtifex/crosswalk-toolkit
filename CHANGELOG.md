# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.3.1] - 2026-12-16

### Fixed
- **CDIF `WebAPI` Distribution Labels**: Parameterized `DdiCodebookCdifConverter.__init__` with optional `api_service_type` and `api_endpoint_name` and added URL-based fallback inference (`/api/datasets/` → `Dataverse REST API`, `/api/catalog/` → `IHSN NADA REST API`, otherwise `Repository REST API`) so Dataverse and generic repositories are no longer mislabeled as `IHSN NADA REST API`.

## [0.3.0] - 2026-12-12

### Added
- **Dataverse JSON & `DataverseDataset` Sniffing**: `detect_spec()` in `dartfx.crosswalk.sniff` now recognizes Dataverse metadata JSON payloads (Native API `data.latestVersion.metadataBlocks`, `exporter=dataverse_json` `datasetVersion.metadataBlocks`, and bare `datasetVersion` dicts) as well as `DataverseDataset` instances as `dataverse@6.0`.

## [0.2.0] - 2026-12-12

### Added
- **Unified Validation Orchestration (`SpecValidator` & `CrosswalkEngine.validate()`)**:
  - Added `SpecValidator` ABC in `base.py` and built-in validator dispatchers for all 7 specifications (`dcat`, `cdif`, `croissant`, `ddi-c`, `ddi-l`, `ddi-cdi`, `fairschema`) under `dartfx.crosswalk.validators`.
  - Added `register_validator()`, `list_validators()`, and `validate(payload, spec=None, *, profile=None, strict=False, include_profile=True, include_shacl=True, max_issues=200) -> ValidationReport` returning the shared `dartfx.utils.validation.ValidationReport`.
  - Added `dartfx-xwalk validate <paths...>` CLI command supporting `--spec`, `--profile`, `--strict`, `--no-profile`, `--no-shacl`, `--max-issues`, `--format markdown|json`, and `--workers N` (`ProcessPoolExecutor` batch validation).
- **IR-Based `DdiLifecycleWriter` (`ddi-l@4.0` / `ddi-l@3.3`) and `DdiCdiWriter` (`ddi-cdi@1.0`)**: Registered in `CrosswalkEngine` so any `SpecReader` (including plugin specs like `nada` and `socrata`) can convert to DDI-Lifecycle and DDI-CDI through `FairMetadataIR`.
- **NADA JSON Sniffing Fallback**: `detect_spec()` recognizes World Bank / IHSN NADA metadata JSON payloads (`study_desc`, `doc_desc`, `document_description`, `table_description`, `series_description`, `project_desc`, `image_description`) as `nada@5.0`.

### Fixed
- **CDIF `MonetaryGrant.identifier`**: Wrapped `grant_number` in `Identifier` when building CDIF `MonetaryGrant` entries in `_cdif_builder.py`.

## [0.1.0] - 2026-12-06

### Added
- **Hub-and-Spoke Crosswalk Engine (`CrosswalkEngine`)**: Central orchestrator converting dataset metadata via the 10-facet `FairMetadataIR` Pydantic v2 hub (`identification`, `descriptive`, `agents`, `coverage`, `access_and_rights`, `methodology`, `distributions`, `structure`, `codelists`, `provenance`) with multilingual (`I18nText`) support.
- **Version & Profile Addressing (`SpecRef`)**: Supports `spec[@version][:profile[,profile...]]` syntax with default versions `ddi-c@2.6`, `ddi-l@4.0`, `croissant@1.1`, `dcat@3.0`, `cdif@2.0`, `fairschema@1.0`, and `ddi-cdi@1.0`.
- **Declarative Mapping Registry (`MappingRegistry`)**: YAML-backed mappings per specification (`ddi-c`, `ddi-l`, `ddi-cdi`, `dcat`, `cdif`, `croissant`, `fairschema`) with SKOS/SSSOM match predicates, `since_version`/`until_version` ranges, `version_overrides`, and composite profile resolution.
- **Compatibility & Matrix Engine (`CompatibilityAssessor`)**: Static (`assess()` / `assess_compatibility()`) and instance-level (`assess_instance()`) fidelity scoring with same-specification lossless preservation, `lost`/`degraded`/`missing_required`/`missing_recommended` diagnostics, pairwise `CompatibilityMatrix` (Rich console table default, Markdown, CSV, LaTeX, JSON, `--all` multi-version mode), SSSOM TSV export, and in-depth `CrosswalkCoverageReport` (`engine.generate_report()` / `dartfx-xwalk report`) with Property × Standard views across interactive offline HTML, Markdown, CSV, JSON, and Rich console tables.
- **Built-in Readers & Writers**:
  - `DdiCodebookReader` / `DdiCodebookWriter` (`2.6`, `2.5`, `1.2.2`).
  - `DdiLifecycleReader` (`4.0`, `3.3`) powered by `dartfx-ddi`'s `ddilifecycle` (`model`, `model_3_3`, `stream_ddil`, `codec_3_3`).
  - `DcatReader` (including `dataset_uri` catalog selection, `dcat:contactPoint`, `dcterms:bibliographicCitation`, `foaf:page`) / `DcatWriter` (`us`, `w3c`, `ap`, `ap-hvd`), plus public `DdiCodebookDcatConverter` & `codebook_to_dcat_graph`.
  - `CdifReader` / `CdifWriter` (`discovery`, `data_description`, `complete`), plus public `DdiCodebookCdifConverter`.
  - `CroissantReader` / `CroissantWriter` (`1.1`, `1.0`), including `conformsTo`, `cr:isEnumeration` code-list round-trips, `equivalentProperty`, `isArray`, multilingual maps, and RAI metadata.
  - `FairSchemaReader` (`#/$defs/` `$ref` & `allOf` resolution) / `FairSchemaWriter` (`file_id` filtering & multi-file collision disambiguation).
- **Direct Fast-Path Bridges**: `DdiCodebookToLifecycleBridge`, `DdiCodebookToCdiBridge`, `DdiLifecycleVersionBridge` (`ddi-l@3.3 <-> ddi-l@4.0` with `validate_ddi33_compatibility` warnings), `FairSchemaToDdiLifecycleBridge`, and `FairSchemaToDdiCdiBridge`.
- **Auto-Sniffing Helper (`detect_spec`) & Plugin Architecture**: Programmatic `detect_spec()` helper, `SpecReader.sniff()` hook, and `importlib.metadata` entry-point discovery (`dartfx.crosswalk.readers`, `dartfx.crosswalk.writers`, `dartfx.crosswalk.mappings`).
- **In-Depth Crosswalk Coverage Reports (`CrosswalkCoverageReport`)**: Property-by-standard crosswalk matrices flagging match quality, `core`/`extended` tiers, requirement level, native paths, domain heatmaps, pairwise diffs, and quantified **FAIR Practices & Reusability** scores (`variable_cascade`, `reusable_codelists`, `reusable_categories`, `reusable_concepts`, `reusable_questions`) — exportable to standalone interactive **HTML**, **Markdown**, **CSV**, **JSON**, and Rich console **table** via `engine.generate_report()` and `dartfx-xwalk report` (auto-writing to `./crosswalk_report.<ext>` for non-table formats).
- **Maximal Round-Trip & Idempotency Test Suite**: Verified 100% same-spec preservation and second-pass idempotency across `ddi-c@2.6`, `ddi-c@2.5`, `dcat:ap-hvd`, `cdif:complete`, `croissant@1.1`, and `fairschema@1.0`.
- **Typer CLI (`dartfx-xwalk`)**: `specs`, `detect`, `convert` (optional `--from`, `--rdf-format`), `assess` (optional `--from` with file), `matrix`, and `report` commands.
- **Sphinx Documentation**: Full user guide (`overview`, `quickstart`, `architecture`, `specifications`, `assessment`, `plugins`, `cli`) and autodoc API reference.
