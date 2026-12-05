# Benchmark protocol

The benchmark covers six prepared datasets, with five successful searches per dataset in each of two configurations. Both configurations use the same prepared data for each material. The [results workbook](index.md#explore-or-download) records the settings and results of each search.

## Search and validation

| During or after search | With search checks | Without search checks |
|---|---|---|
| Mandatory numerical and reference-state admission | Applied | Applied |
| Optional reference-state tangent stability during search | Applied | Omitted |
| Optional sampled strong ellipticity during search | Applied for rubber, skin, myocardium and soft elastomer | Omitted |
| Post-search float64 audit, sampled applicability, constitutive checks and configured finite-element tests | Applied | Applied |

The benchmark budget is up to 5,000 generations with a variance-scaled stopping target of `1e-4`. For the saved timings, see the **Executed target MSE** column in the workbook. The declared search uses 16 islands, 1,000 individuals per island, a tree-size setting of 64, and batches of 32. The configured subset size is usually 256, with a 112-point override in the newer myocardium configuration. Search runtimes reflect the work each search performed.

The BCC search also allows Softplus, a smooth maximum. The two configurations use independent searches. Differences in runtimes and pass rates can reflect random variation and differences in run settings as well as the search checks.

## Metrics and model selection

The benchmark uses weighted MSE over Rust's nominal stress targets, including applicable boundary targets. Residuals are tag-balanced for all materials except soft elastomer, which uses uniform weights. The unweighted score pools the supplied nominal stresses and, where available, Cauchy pressures \(\{p_i\}\) and their predictions \(\{\hat p_i\}\). See [fit metrics](../mathematics.md#how-the-fit-is-scored).

$$
R^2=1-\frac{\sum_i(p_i-\hat p_i)^2}{\sum_i(p_i-\bar p)^2}.
$$

A loading mode can pool several branches. A short branch with little variation can have poor or negative \(R^2\) even when the pooled score is high. The workbook contains loading-mode and branch scores for individual models, at the precision of the saved reports.

**Best passing fit:** the model with the lowest weighted MSE among those that pass the required validation checks and cover all configured deformation ranges.

**Simpler passing fit:** a selected model with fewer fitted energy coefficients or a simpler mathematical expression that retains a comparable fit quality.

The model with the lowest weighted MSE does not necessarily have the highest $R^2$.

The simplified equations use coefficients $c_1,c_2,\ldots$, whose numerical values are listed below each equation. The coefficient count excludes fixed exponents, reference offsets, material directions, dispersion values and operator settings.

The displayed laws omit additive energy constants where applicable. These constants do not affect stress or tangent. The original exports retain their reference offsets.

The [post-search comparison](ablation.md#which-returned-models-pass-post-search-checks) uses the float64 audit, six required constitutive checks (stress, tangent, objectivity, stress covariance, reference and domain), and the configured FEM checks. An applicable symmetry failure also rules out a pass. These counts use model occurrences and require an affirmative result for every required check. The denominator includes all returned laws.

The qualified counts also require the common passing intervals from the applicability scan to cover the configured ranges. A finite passing interval satisfies the criterion when it contains the full configured range for that loading path. Free-DOF convergence and robustness were generally outside the original benchmark configuration. The [solver integration follow-up](../solver-integration.md#benchmark-verification) reports the later Foam checks. All reported fits use the supplied curves, with no independent holdout.

## Data coverage

| Dataset | Rows | Observable | Material profile | Configured stress unit |
|---|---:|---|---|---|
| Treloar rubber | 53 | Uniaxial, equibiaxial and planar nominal stress | Incompressible isotropic | MPa |
| Porcine skin | 402 | Two nominal biaxial stress components | Incompressible anisotropic | MPa |
| Human myocardium | 120 | Oriented shear and biaxial stress | Incompressible anisotropic with dispersion, without ln, sqrt, cube and div operators | kPa |
| Soft elastomer | 512 | Single nominal uniaxial curve | Incompressible isotropic | kPa |
| Footwear heel foam | 202 | Mean tensile and compressive nominal stress | Compressible isotropic | MPa |
| BCC beam lattice | 653 | Reduced cubic loading families | Compressible cubic | MPa (archived label) |

The archived BCC runs labeled their inputs MPa. They used the same 653-row CSV as the [BCC example](../examples/soft_beam.md#2-prepare-the-lattice-data), which converts the source stresses and pressures from Pa to kPa. Since Rend uses the CSV values directly, read the archived BCC stress values in kPa and the MSE values in kPa².

Five searches reuse the same measured or simulated input for each material. The [material pages](index.md) give the transformations and interpretation limits. The [source page](sources.md) links to the original studies and datasets.
