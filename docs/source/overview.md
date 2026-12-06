# Overview

Metadata standards in the FAIR data ecosystem serve different communities and levels of granularity:

- **Discovery catalogs** (`DCAT-3`, `DCAT-US`, `DCAT-AP`, `DCAT-AP HVD`) focus on dataset-level discovery, licensing, and EU High-Value Dataset compliance.
- **ML & AI readiness** (`MLCommons Croissant 1.0 / 1.1`) focus on distribution files, record sets, typed fields, enumerations, and responsible-AI provenance.
- **Social & cross-domain research** (`DDI-Codebook`, `DDI-Lifecycle`, `DDI-CDI`, `CDIF 2.0`) capture rich variable-level semantics, questions, code lists, missing values, and summary statistics.
- **Validation & schema authoring** (`FAIR Data JSON Schema`) combine JSON Schema Draft 2020-12 validation with `fair:*` semantic annotations.

## Why a Hub-and-Spoke Crosswalk Package?

Writing pairwise converters between $N$ specifications leads to $O(N^2)$ maintenance overhead and circular package dependencies across specification toolkits.

`dartfx-crosswalk` solves this by sitting **above** the individual specification packages in a strictly acyclic dependency graph:

```text
  Platform / API layer:   dartfx-fairproxy-api, dartfx-nada, dartfx-socrata
                                         │
                                         ▼
  Crosswalk hub layer:           dartfx-crosswalk
                         ┌───────┬───────┼───────┬───────┐
                         ▼       ▼       ▼       ▼       ▼
  Specification layer:  ddi    dcat    cdif  croissant fairschema
```

- **Hub-and-spoke ($2N$)**: Every specification implements a `SpecReader` (`source -> FairMetadataIR`) and/or `SpecWriter` (`FairMetadataIR -> target`).
- **Direct fast-path bridges**: When a lossless intra-family converter already exists (such as `ddi-c -> ddi-l`, `ddi-c -> ddi-cdi`, `fairschema -> ddi-l`, `fairschema -> ddi-cdi`), `CrosswalkEngine` automatically routes through a registered `DirectBridge` while still computing declarative compatibility diagnostics.
- **Zero circular dependencies**: Lower-level specification toolkits never depend on `dartfx-crosswalk`. Proprietary or domain toolkits (like `dartfx-socrata`) plug into `dartfx-crosswalk` via Python entry points.
