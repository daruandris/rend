# Benchmark results

Rend searched for strain-energy laws on **six datasets**, with **five searches per configuration**. A model **qualifies** for the table below when it passes the required post-search checks and its sampled applicability intervals cover every configured range. The [search-check comparison](ablation.md#which-returned-models-pass-post-search-checks) counts post-search passes before applying the coverage criterion.

**With search checks** applies a reference-state stability filter during search, plus sampled strong ellipticity for rubber, skin, myocardium and soft elastomer. **Without search checks** omits those two optional filters. Both configurations retain mandatory candidate admission and post-search validation.

| Dataset | Highest qualifying R², with checks | Highest qualifying R², without checks | Qualified / returned, with checks | Qualified / returned, without checks |
| --- | ---: | ---: | ---: | ---: |
| [Treloar rubber](treloar.md) | 0.99948 | 0.99929 | 77/77 | 58/59 |
| [Porcine skin](skin.md) | 0.96463 | 0.96163 | 82/96 | 71/151 |
| [Human myocardium](heart.md) | 0.97189 | 0.96436 | 128/173 | 70/205 |
| [Soft elastomer](soft_elastomer.md) | 0.99998 | 0.99992 | 57/57 | 28/28 |
| [Footwear heel foam](foam_new_heel.md) | 0.99938 | 0.99914 | 72/130 | 42/107 |
| [BCC beam lattice](bcc.md) | 0.96763 | 0.97217 | 48/119 | 36/115 |

Rubber and soft elastomer retained high fit scores and qualification rates in both configurations. Skin and myocardium returned more models without the optional checks, and fewer qualified.

Rend fits constitutive equations directly to the supplied stress data. Each material page shows the model’s own fit score beside its equation and plot. The BCC and skin results illustrate why the best raw fit and the best passing fit are reported separately.

## Explore or download

- Open a material page for a best passing law, a simpler alternative, coefficient counts, and measured-versus-predicted stress plots for each search configuration.
- [Compare post-search pass rates](ablation.md#which-returned-models-pass-post-search-checks), [Benchmark protocol](methodology.md), [Runtime and post-search validation](performance.md)
- [See which benchmark laws passed the solver integration tests](../solver-integration.md#benchmark-verification)
- [Data and literature sources](sources.md)
- [Download the benchmark results workbook (.xlsx)](../assets/results/rend_benchmark_summary.xlsx) for run settings, model equations, fit scores, checks, applicability intervals and dataset provenance. The downloadable workbook omits the observations worksheet.
