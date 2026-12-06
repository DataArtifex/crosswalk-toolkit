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
