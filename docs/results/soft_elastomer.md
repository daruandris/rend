# Soft elastomer specimen

With search checks, the compact law uses two coefficients instead of three. Without search checks, the two selected models have the same number of coefficients. The compact law has two monomials when expanded, compared with three in the best fit.

## Fit and sampled checks

| Search configuration | Returned models | Qualified / returned | Highest R² | Highest qualifying R² |
| --- | ---: | ---: | ---: | ---: |
| With search checks | 57 | 57/57 | 0.99998 | 0.99998 |
| Without search checks | 28 | 28/28 | 0.99992 | 0.99992 |

See the [benchmark protocol](methodology.md) for the search settings and sampled checks. See the [operator reference](../operators.md#mathematical-meaning) for the invariants used below.

The summary reports the highest unweighted score in each group. The highlighted best passing fit is selected by weighted MSE.

## With search checks

### Best passing fit

**Run 3, model 1**

- 3 fitted energy coefficients
- Weighted MSE of 0.0003210398 kPa²

| Fit score | Overall | Uniaxial |
| --- | ---: | ---: |
| $R^2$ | **0.99998** | 0.99998 |

$$
W(\mathbf F)=c_{1} (\bar I_1-3) \ln{\left((\bar I_2-3)^{2} + c_{2} \right)} + c_{3} \ln{\left(\frac{1}{c_{2}} (\bar I_2-3)^{2} + 1 \right)}
$$

$$
\begin{aligned}c_{1}&=1.01173997,\qquad c_{2}=5.63724518,\qquad c_{3}=1.087195729\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=1.01173997 \left(\bar I_1\bigl(\mathbf F\bigr) - 3.0 - -1.07458019\right) \ln{\left(\left(\bar I_2\bigl(\mathbf F\bigr) - 3.0\right)^{2} + 5.63724518 \right)} - 1.880191326
    $$

![Soft elastomer stress versus loading, best passing fit, with search checks](../assets/results/soft_elastomer_on_01_r03.webp)

### Simpler passing fit

**Run 4, model 8**

- 2 fitted energy coefficients
- Weighted MSE of 0.01521257 kPa²

| Fit score | Overall | Uniaxial |
| --- | ---: | ---: |
| $R^2$ | **0.99883** | 0.99883 |

$$
W(\mathbf F)=\frac{c_{1} (\bar I_1-3)}{c_{2} - (\bar I_1-3)}
$$

$$
\begin{aligned}c_{1}&=27.10157929,\qquad c_{2}=14.61417866\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=\left(-1\right) 27.10157967 + \frac{396.06732178}{14.61417866 - \left(\bar I_1\bigl(\mathbf F\bigr) - 3.0\right)}
    $$

![Soft elastomer stress versus loading, simpler passing fit, with search checks](../assets/results/soft_elastomer_on_08_r04.webp)

## Without search checks

### Best passing fit

**Run 3, model 1**

- 2 fitted energy coefficients
- Weighted MSE of 0.0009903105 kPa²

| Fit score | Overall | Uniaxial |
| --- | ---: | ---: |
| $R^2$ | **0.99992** | 0.99992 |

$$
W(\mathbf F)=(\bar I_2-3) \left(c_{1} (\bar I_2-3) + c_{2}\right)^{2}
$$

$$
\begin{aligned}c_{1}&=0.36047387,\qquad c_{2}=1.39705729\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=\left(- 0.36047387 \left(\bar I_2\bigl(\mathbf F\bigr) - 3.0\right) - 1.39705729\right)^{2} \left(\bar I_2\bigl(\mathbf F\bigr) - 3.0\right) - 0.0
    $$

![Soft elastomer stress versus loading, best passing fit, without search checks](../assets/results/soft_elastomer_off_01_r03.webp)

### Simpler passing fit

**Run 4, model 2**

- 2 fitted energy coefficients
- Weighted MSE of 0.001500648 kPa²

| Fit score | Overall | Uniaxial |
| --- | ---: | ---: |
| $R^2$ | **0.99988** | 0.99988 |

$$
W(\mathbf F)=(\bar I_1-3) \left(c_{1} (\bar I_1-3) + c_{2}\right)
$$

$$
\begin{aligned}c_{1}&=0.1953078612,\qquad c_{2}=1.743014902\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=\left(1.97201967 - - 0.44193649 \left(\bar I_1\bigl(\mathbf F\bigr) - 3.0\right)\right)^{2} - 3.888861656
    $$

![Soft elastomer stress versus loading, simpler passing fit, without search checks](../assets/results/soft_elastomer_off_02_r04.webp)

## Source and data preparation

**Original source:** [publication / dataset](https://doi.org/10.1038/s41524-024-01489-y). Single-rate, single-specimen uniaxial tensile response of a soft elastomer.

The source records 66,672 finite raw samples. The chosen nonnegative, pre-peak data are aggregated into 512 uniformly spaced stretch bins using medians (not monotonic-force censoring). The converter assumes initial width 12 mm, thickness 2 mm and gauge length 30 mm. One `Xi=0.5, R1, 0.001 s−1` test, not independent replicates.

**Methodological caveat:** The high R² reflects a smoothed single monotonic branch, not evidence of rate independence, loading/unloading behavior, damage resistance or cross-specimen generalization.
