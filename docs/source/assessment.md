# Compatibility Assessment & Matrices

Every conversion or assessment produces a structured `CrosswalkReport` comparing the source and target specifications against `FairMetadataIR`.

## Diagnostic Categories

| Category | Meaning |
| :--- | :--- |
| `preserved` (`exact_count`) | Source IR path is preserved without semantic loss in the target specification. |
| `degraded` | Source IR path maps to `closeMatch`, `broadMatch`, or `narrowMatch` in the target (partial semantic loss). |
| `lost` | Source IR path is `unmapped` in the target specification and will be dropped. |
| `missing_required` | Target specification (or profile) marks an IR path as `required`, but it is unmapped or absent in the source. |
| `missing_recommended` | Target specification marks an IR path as `recommended`, but it is unmapped or absent in the source. |

## Compatibility Computation Methodology

Compatibility is a **directed** measure (`source -> target`) computed by `CompatibilityAssessor._evaluate()` over a set of evaluated IR paths $P$:

- In **static** assessment (`assess_specs(source, target)`), $P$ is the set of all IR paths supported by the resolved `source` mapping (i.e., all paths whose source mapping rule is not `unmapped`).
- In **instance** assessment (`assess_instance(ir, target)`), $P$ is `ir.populated_paths()` — only the IR paths that actually contain values in the given dataset.

### Match Weights (SKOS / SSSOM)

Each declarative mapping entry in `mappings/*.yaml` assigns a SKOS/SSSOM match predicate relating the specification's native element to the canonical `FairMetadataIR` path. Each match predicate carries a fixed preservation weight $w(m) \in [0, 1]$:

| SKOS / SSSOM Match | Weight $w(m)$ | Interpretation |
| :--- | :---: | :--- |
| `exactMatch` | `1.00` | Equivalent semantics and granularity in `FairMetadataIR`. |
| `closeMatch` | `0.85` | Closely aligned, with minor structural or semantic approximation. |
| `broadMatch` | `0.65` | Target element is broader / less specific than the IR path. |
| `narrowMatch` | `0.50` | Target element is narrower or only partially captures the IR path. |
| `unmapped` | `0.00` | Not representable in the target specification (`lost`). |

All paths in $P$ are weighted **equally** (uniform path weighting — there is no per-facet multiplier).

### Scoring Formula

For each path $p \in P$, let $m_{\text{src}}(p)$ and $m_{\text{tgt}}(p)$ be the resolved match predicates in the source and target specifications (defaulting to `unmapped` if absent). The per-path preservation score $s(p)$ is:

1. **Lost** ($m_{\text{tgt}}(p) = \text{unmapped}$):
   $$s(p) = 0.0$$
   The path is recorded in `report.lost`.

2. **Same-specification preservation** (`source.spec == target.spec`, $m_{\text{src}}(p) \neq \text{unmapped}$, and $w(m_{\text{tgt}}(p)) \ge w(m_{\text{src}}(p))$):
   $$s(p) = 1.0$$
   When comparing versions or profiles of the **same** specification (for example `ddi-c@2.5 -> ddi-c@2.6`, `ddi-l@3.3 <-> ddi-l@4.0`, or `croissant@1.0 -> croissant@1.1`), a field that maps to `closeMatch` or `narrowMatch` relative to the canonical IR does **not** lose fidelity against itself if the target version/profile retains at least the same match quality. Such paths count toward `exact_count` and are not flagged as `degraded`. Downgrades that drop fields (e.g., `croissant@1.1 -> croissant@1.0` dropping `structure.variables.concept_ref` and `multilingual.i18n`) still score `0.0` as `lost`, and profile narrowings that lower the match rank still incur degradation.

3. **Cross-specification (or downgraded same-specification) mapping**:
   $$s(p) = w\bigl(m_{\text{tgt}}(p)\bigr)$$
   If $m_{\text{tgt}}(p) = \text{exactMatch}$, the path increments `exact_count`; otherwise it is recorded in `report.degraded`.

The overall `fidelity_score` is the unweighted arithmetic mean over all evaluated paths, rounded to 4 decimal places (or `1.0` when $|P| = 0$):

$$\text{fidelity\_score} = \frac{1}{|P|} \sum_{p \in P} s(p)$$

### Asymmetry & Profile Gaps

- **Directionality**: Scores are inherently asymmetric. A minimal specification converting to a rich specification (e.g., `dcat -> ddi-c`) typically scores high because most of the small source path set $|P|$ exists in the target, whereas `ddi-c -> dcat` scores lower because many variable-level and methodology paths in DDI-C are `unmapped` in DCAT.
- **Profile compliance (`missing_required` / `missing_recommended`)**: Target paths marked `required` or `recommended` that are absent from $P$ are reported in `missing_required` and `missing_recommended` for validation and gap analysis, but do **not** reduce `fidelity_score` (which measures source-information preservation).

## Static vs. Instance Assessment

- **Static (`engine.assess(source_spec, target_spec)`)**: Evaluates all IR paths supported by `source_spec` against `target_spec`. Useful for comparing standards, versions, or profiles before choosing a target.
- **Instance (`engine.assess_instance(source, source_spec, target_spec)`)**: Reads `source` into `FairMetadataIR` and evaluates only the paths actually populated in that dataset (`ir.populated_paths()`), alongside any target `required`/`recommended` gaps.

## Pairwise Compatibility Matrices

`engine.generate_matrix(spec_refs)` computes the full $N \times N$ directed compatibility matrix across any list of `SpecRef` strings (with the diagonal fixed at `100%` / `1.0000`) and supports six output formats via Python or the `dartfx-xwalk matrix` CLI (`table` is the default in the CLI, and `--all` includes every declared specification version):

```python
matrix = engine.generate_matrix(
    ["ddi-c@2.6", "dcat:ap-hvd", "cdif:complete", "croissant@1.0", "croissant@1.1", "fairschema"]
)

matrix.to_markdown()                  # GitHub-flavored Markdown table
matrix.to_csv()                       # CSV table of fidelity scores
matrix.to_json()                      # Full structured JSON with diagnostics
matrix.to_latex()                     # Publication-ready LaTeX tabular environment
engine.assessor.export_sssom_tsv()    # SSSOM-compliant TSV mapping table
```

## In-Depth Property-by-Standard Crosswalk Reports

For fine-grained exploration of every canonical IR property across standards, use `engine.generate_report()` (or the `dartfx-xwalk report` CLI command). Each row represents a canonical `FairMetadataIR` property grouped by domain, and each column represents a resolved specification/version/profile with its SKOS match level, requirement flag (`required` / `recommended` / `optional`), native element path, and loss notes:

```python
report = engine.generate_report(
    ["ddi-c@2.6", "ddi-l@4.0", "dcat:ap-hvd", "cdif:complete", "croissant@1.1", "fairschema"]
)

report.to_html()                      # Self-contained interactive HTML explorer (offline-ready)
report.to_markdown()                  # Full Markdown report with summary, domain breakdown & property matrix
report.to_csv()                       # Wide-format CSV (match, requirement, target_path per standard)
report.to_json()                      # Structured JSON payload (CrosswalkCoverageReport)
```

The interactive HTML explorer (`to_html()` / `dartfx-xwalk report -f html -o crosswalk.html`) has zero external dependencies and includes:
- **Property × Standard Matrix**: Sticky headers, collapsible domains, live search across IR paths and native elements, match/requirement/differences-only filters, column toggles, native path toggle, and a slide-over property inspector drawer.
- **Domain Coverage Heatmap**: Per-domain weighted scores and mapped counts across standards (click any cell to filter the property matrix to that domain).
- **Pairwise Compatibility Matrix**: Directed `Source -> Target` heatmap where clicking any cell opens a live diff drawer showing preserved, degraded, lost, and missing-required fields.
- **Standards Overview**: Stacked match-breakdown bars, coverage metrics, profile constraints, dark/light theme toggle, and one-click filtered CSV/JSON export.

## In-Depth Property-by-Standard Crosswalk Reports

While the pairwise matrix summarizes aggregate directed fidelity, `engine.generate_report()` (and `dartfx-xwalk report`) produces a full **Property × Standard** `CrosswalkCoverageReport` with every canonical IR property as a row and every compared specification as a column — including match quality (`exactMatch`, `closeMatch`, `broadMatch`, `narrowMatch`, `unmapped`), requirement level (`required`, `recommended`, `optional`), native element paths, loss notes, per-domain summaries, and the embedded pairwise compatibility matrix:

```python
report = engine.generate_report(
    ["ddi-c@2.6", "ddi-l@4.0", "dcat:ap-hvd", "cdif:complete", "croissant@1.1", "fairschema"],
    domains=None,  # Optional domain filter, e.g. ["structure", "questions", "practices"]
    tier="all",    # "all", "core", or "extended"
)

report.to_html(title="FAIR Metadata Crosswalk Explorer")  # Standalone interactive HTML explorer
report.to_markdown(include_paths=True)                    # Full Markdown report with native paths
report.to_csv()                                           # Wide CSV (tier, match, requirement, target_path)
report.to_json()                                          # Full structured Pydantic JSON
```

### Property Tiers & FAIR Practices Quantification

Canonical IR paths in `ir_facets.yaml` are organized by **domain** (including `structure`, `codelists`, `statistics`, `questions`, and `practices`) and tagged with a **`tier`**:

- **`core`**: Baseline discovery, access, distribution, and core tabular variable attributes (`structure.variables.name`, `label`, `description`, `data_type`, `concept_ref`, `unit`, `measurement_level`, etc.).
- **`extended`**: Survey-grade extensions (`structure.variables.weight_var`, `universe`, `structure.variable_groups`, `statistics.weighted`, `questions.*`) and **architectural practices** (`practices.variable_cascade`, `practices.reusable_codelists`, `practices.reusable_categories`, `practices.reusable_concepts`, `practices.reusable_questions`).

Each standard's `SpecCoverageSummary.practices_score` quantifies its weighted support across the `practices` domain (`0%`–`100%`), surfaced in the console summary table, Markdown summary, JSON payload, and interactive HTML **Standards Overview** cards.

The standalone **interactive HTML explorer** (`--format html`, zero external CDN dependencies) includes:
- **Property × Standard Matrix**: Sticky headers and property column, collapsible domain groups, live search across IR paths/labels/native elements, match & requirement filters, a **Differences Only** filter, native-path toggle, column toggles, and a slide-over detail drawer for every property.
- **Domain Coverage Heatmap**: Domain × Standard coverage percentages and mapped counts; click any domain cell to jump straight to its properties.
- **Pairwise Compatibility Matrix**: Interactive `Source → Target` fidelity heatmap; click any cell to inspect exact **Preserved**, **Degraded**, **Lost**, and **Missing Required** fields for that conversion pair.
- **Standards Overview**: Per-standard stacked breakdown bars (`Exact / Close / Broad / Narrow / Unmapped`), weighted scores, and profile constraint counts, plus built-in client-side CSV/JSON export and light/dark theme toggle.

## Assessment vs. Validation

- **`assess` (`CrosswalkReport`)**: Evaluates *mapping fidelity and loss* between a source specification and a target specification (or populated IR instance).
- **`validate` (`ValidationReport`)**: Evaluates the *generated target artifact itself* for Level 1 (`schema`) validity and Level 2 (`profile`) conformance and quality scoring via `CrosswalkEngine.validate()` and `dartfx-xwalk validate`.
