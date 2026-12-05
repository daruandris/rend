# What changes when search checks are omitted?

The benchmark compares searches with and without optional physics filters. For foam and the BCC lattice, the optional filter is reference-state stability. The other datasets also use sampled strong ellipticity. The [benchmark protocol](methodology.md) records the settings and differences between searches.

## Which returned models pass post-search checks?

![Share of returned laws passing post-search checks with and without optional search checks. Each bar is labelled with its pass count and total. Exact counts are available in the runtime and post-search validation table.](../assets/results/post-search-pass-rates.png)

The denominator includes every returned model occurrence. A pass requires the float64 audit, the required constitutive and FEM checks, and any applicable symmetry verdict. The [qualifying counts on the Results overview](index.md) also require sampled coverage of every configured range.

Skin and BCC show higher post-search pass rates with search checks enabled. Both groups pass for Treloar and soft elastomer, while myocardium and foam show similar rates between configurations. The searches used independent random seeds, and some saved settings differ. See the [exact counts and runtimes](performance.md).

## Best fit among candidates with sampled coverage

The following table applies the benchmark's full selection criteria, including coverage of the configured intervals. See [model selection](methodology.md#metrics-and-model-selection).

| Dataset | Minimum passing weighted MSE, with / without |
| --- | ---: |
| [Treloar rubber](treloar.md) | 0.000215187 / 0.000401575 |
| [Porcine skin](skin.md) | 0.000283436 / 0.000317261 |
| [Human myocardium](heart.md) | 0.0482124 / 0.062474 |
| [Soft elastomer](soft_elastomer.md) | 0.00032104 / 0.000990311 |
| [Footwear heel foam](foam_new_heel.md) | 7.98372e-06 / 1.42715e-05 |
| [BCC beam lattice](bcc.md) | 0.00160217 / 0.00132073 |

Weighted MSE is in the squared stress unit shown on each material page. Each highlighted equation has its own $R^2$ and stress plot.
