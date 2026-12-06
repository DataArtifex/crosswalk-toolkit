# Architecture

## Canonical Intermediate Representation (`FairMetadataIR`)

`FairMetadataIR` is a Pydantic v2 hub model organized into **10 orthogonal metadata facets**:

| Facet | Key Fields |
| :--- | :--- |
| `identification` | `id`, `identifiers`, `doi`, `urn`, `version`, `landing_page` |
| `descriptive` | `title`, `subtitle`, `abstract`, `keywords`, `themes`, `languages` |
| `agents` | `creators`, `contributors`, `publishers`, `contact_points`, `funders` |
| `coverage` | `temporal`, `spatial_names`, `bboxes`, `universe`, `unit_of_analysis` |
| `access_and_rights` | `license`, `license_name`, `access_rights`, `citation`, `applicable_legislation`, `hvd_categories` |
| `methodology` | `sampling`, `collection_mode`, `collectors`, `cleaning_operations`, `weighting` |
| `distributions` | `files`, `external_resources` |
| `structure` | `tables`, `variables` (with `VariableStats` and `FieldConstraints`) |
| `codelists` | `dict[str, CodeList]` (`CodeCategory` with `value`, `label`, `is_missing`, `frequency`) |
| `provenance` | `source_spec`, `source_version`, `date_created`, `date_modified`, `lineage_notes`, `relations` |

Text fields support `I18nText` (`str | dict[str, str]`) so multilingual metadata from DDI-Codebook, Croissant 1.1, and FAIR Data JSON Schema round-trips without flattening.

Calling `ir.populated_paths()` returns the exact set of dot-separated IR paths populated in an instance (for example, `{"identification.id", "descriptive.title", "structure.variables", "codelists.categories"}`), which drives instance-level fidelity assessment.

## Addressing Specs, Versions & Profiles (`SpecRef`)

Specifications are addressed using `SpecRef` strings of the form:

```text
<spec>[@<version>][:<profile>[,<profile>...]]
```

Examples:
- `ddi-c@2.5` — DDI-Codebook version `2.5`
- `croissant@1.1` — MLCommons Croissant `1.1`
- `dcat:ap-hvd` — W3C DCAT-3 (default version `3.0`) with EU DCAT-AP HVD profile
- `cdif@2.0:discovery,data_description` — CDIF `2.0` combining `discovery` and `data_description` profiles

## Declarative Mapping Registry

Each specification ships a declarative YAML mapping file under `src/dartfx/crosswalk/mappings/` (or registers one via an entry point). Each mapping entry declares:

- `ir_path`: Canonical IR facet path (e.g., `codelists.categories`)
- `target_path`: Native path/property in the specification (e.g., `cdi:hasDefinedTermSet`)
- `match`: SKOS/SSSOM match predicate (`exactMatch`, `closeMatch`, `narrowMatch`, `broadMatch`, `unmapped`)
- `requirement`: `required`, `recommended`, or `optional`
- `since_version` / `until_version`: Version range gating
- `version_overrides`: Explicit per-version overrides
- `profiles`: Per-profile overrides (composite profiles resolve by taking the **best match** and **strictest requirement** across active profiles)

## Direct Fast-Path Bridges

When `engine.convert(source, source_spec, target_spec)` is called:

1. If a `DirectBridge` is registered for `(source_spec.spec, target_spec.spec)` (and `strategy="auto"` or `"direct"`), the engine runs the direct converter (`strategy="direct"`).
2. Otherwise, it runs the hub-and-spoke pipeline: `SpecReader.read()` -> `FairMetadataIR` -> `SpecWriter.write()` (`strategy="ir"`).
3. In both cases, the engine attaches a `CrosswalkReport` computed from the declarative registry.
