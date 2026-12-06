# Compatibility Assessment & Matrices

Every conversion or assessment produces a structured `CrosswalkReport` comparing the source and target specifications against `FairMetadataIR`.

## Diagnostic Categories

| Category | Meaning |
| :--- | :--- |
| `preserved` | Source IR path maps to `exactMatch` in the target specification. |
| `degraded` | Source IR path maps to `closeMatch`, `narrowMatch`, or `broadMatch` in the target (partial semantic loss). |
| `lost` | Source IR path is `unmapped` in the target specification and will be dropped. |
| `missing_required` | Target specification (or profile) marks an IR path as `required`, but it is unmapped or absent in the source. |
| `missing_recommended` | Target specification marks an IR path as `recommended`, but it is unmapped or absent in the source. |

## Fidelity Score

The `fidelity_score` (`0.0` to `1.0`) weights each mapped field by its SKOS/SSSOM match quality:

- `exactMatch`: `1.0`
- `closeMatch`: `0.85`
- `broadMatch`: `0.65`
- `narrowMatch`: `0.5`
- `unmapped`: `0.0`

## Static vs. Instance Assessment

- **Static (`engine.assess(source_spec, target_spec)`)**: Evaluates all IR paths supported by `source_spec` against `target_spec`. Useful for comparing standards or profiles before choosing a target.
- **Instance (`engine.assess_instance(source, source_spec, target_spec)`)**: Reads `source` into `FairMetadataIR` and evaluates only the paths actually populated in that dataset (`ir.populated_paths()`), alongside any target `required`/`recommended` gaps.

## Pairwise Compatibility Matrices

`engine.generate_matrix(spec_refs)` computes the full $N \times N$ directed compatibility matrix across any list of `SpecRef` strings and supports five export formats:

```python
matrix = engine.generate_matrix(
    ["ddi-c@2.5", "dcat:ap-hvd", "cdif:complete", "croissant@1.0", "croissant@1.1", "fairschema"]
)

matrix.to_markdown()                  # GitHub-flavored Markdown table
matrix.to_csv()                       # CSV table of fidelity scores
matrix.to_json()                      # Full structured JSON with diagnostics
matrix.to_latex()                     # Publication-ready LaTeX tabular environment
engine.assessor.export_sssom_tsv()    # SSSOM-compliant TSV mapping table
```
