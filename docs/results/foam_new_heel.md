# Footwear foam — new heel

Both search configurations found compact fits above 0.995 in pooled $R^2$. The fit covers the selected tensile and compressive mean curves.

## Fit and sampled checks

| Search configuration | Returned models | Qualified / returned | Highest R² | Highest qualifying R² |
| --- | ---: | ---: | ---: | ---: |
| With search checks | 130 | 72/130 | 0.99938 | 0.99938 |
| Without search checks | 107 | 42/107 | 0.99914 | 0.99914 |

See the [benchmark protocol](methodology.md) for the search settings and sampled checks. See the [operator reference](../operators.md#mathematical-meaning) for the invariants used below.

The summary reports the highest unweighted score in each group. The highlighted best passing fit is selected by weighted MSE.

## With search checks

### Best passing fit

**Run 4, model 1**

- 10 fitted energy coefficients
- Weighted MSE of 7.983724e-06 MPa²

| Fit score | Overall | Uniaxial |
| --- | ---: | ---: |
| $R^2$ | **0.99938** | 0.99938 |

$$
W(\mathbf F)=\left(J_2 + c_{1} (I_1-3)^{2} \sqrt{(\bar I_1-3) + c_{2}}\right) \left(\left(J - c_{3}\right) \left((\bar I_2-3) \left(c_{4} - \frac{c_{5}}{(\bar I_1-3) + c_{6}}\right) + c_{7}\right) + c_{8}\right) - c_{9}\sqrt{(\bar I_1-3)+c_{10}}
$$

$$
\begin{aligned}c_{1}&=0.3908262,\qquad c_{2}=0.25427023,\qquad c_{3}=0.05200244\\ c_{4}&=0.1408841297,\qquad c_{5}=0.1023959552,\qquad c_{6}=0.16211654\\ c_{7}&=0.1458592771,\qquad c_{8}=0.08555164171,\qquad c_{9}=0.02322209\\ c_{10}&=0.00739722\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=0.58664298 \left(0.75781429 \left(\left(\left(-1\right) \left(-0.31690231\right) - \frac{0.23032768}{\bar I_1\bigl(\mathbf F\bigr) - 3.0 + 0.16211654}\right) \left(\bar I_2\bigl(\mathbf F\bigr) - 3.0\right) - -0.32809332\right) \left(J\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) - 0.05200244\right) - -0.14583255\right) \left(\left(I_1\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) - 3.0\right)^{2} \cdot 0.3908262 \sqrt{\bar I_1\bigl(\mathbf F\bigr) - 3.0 + 0.25427023} + J_2\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr)\right) - 0.02322209 \sqrt{\bar I_1\bigl(\mathbf F\bigr) - 3.0 + 0.00739722} - -0.001997265033
    $$

![Footwear heel foam stress versus loading, best passing fit, with search checks](../assets/results/foam_new_heel_on_01_r04.webp)

### Simpler passing fit

**Run 4, model 11**

- 4 fitted energy coefficients
- Weighted MSE of 0.0001612178 MPa²

| Fit score | Overall | Uniaxial |
| --- | ---: | ---: |
| $R^2$ | **0.99518** | 0.99518 |

$$
W(\mathbf F)=- c_{1} (\bar I_1-3) + \left(J_2 + c_{2} (I_1-3)^{2}\right) \left(c_{3} (\bar I_2-3) + c_{4}\right)
$$

$$
\begin{aligned}c_{1}&=0.08565543,\qquad c_{2}=0.21795943,\qquad c_{3}=0.1160173468\\ c_{4}&=0.2211567994\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=0.72763294 \left(\left(I_1\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) - 3.0\right)^{2} \cdot 0.21795943 + J_2\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr)\right) \left(0.15944488 \left(\bar I_2\bigl(\mathbf F\bigr) - 3.0\right) - -0.30394006\right) - 0.08565543 \left(\bar I_1\bigl(\mathbf F\bigr) - 3.0\right) - 0.0
    $$

![Footwear heel foam stress versus loading, simpler passing fit, with search checks](../assets/results/foam_new_heel_on_11_r04.webp)

## Without search checks

### Best passing fit

**Run 1, model 1**

- 6 fitted energy coefficients
- Weighted MSE of 1.427145e-05 MPa²

| Fit score | Overall | Uniaxial |
| --- | ---: | ---: |
| $R^2$ | **0.99912** | 0.99912 |

$$
W(\mathbf F)=c_{1} J_3 J + \frac{c_{2} (I_2-3)^{2}}{\frac{(I_2-3)^{2} e^{J^{3}}}{c_{3} (\bar I_1-3) e^{- c_{4} (\bar I_1-3)^{3}} + c_{5}} + 1} + c_{6} (\bar I_1-3) e^{J^{3}}
$$

$$
\begin{aligned}c_{1}&=0.31883195,\qquad c_{2}=0.01084191044,\qquad c_{3}=1.813843517\\ c_{4}&=0.3123290357,\qquad c_{5}=2.078684037,\qquad c_{6}=0.05031277244\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=\frac{- \left(-1\right) 2.20072389 \cdot 3.31317759 \left(\bar I_1\bigl(\mathbf F\bigr) - 3.0\right) e^{\left(J\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr)\right)^{3}} + 4.12579679 \frac{1}{\left(-1\right) \left(-2.0857904\right) + e^{\left(J\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr)\right)^{3}} \cdot 4.08496046 \frac{1}{e^{\left(\left(\bar I_1\bigl(\mathbf F\bigr) - 3.0\right) \left(-0.67848063\right)\right)^{3}} \cdot 1.8700316 \left(\bar I_1\bigl(\mathbf F\bigr) - 3.0\right) - -2.14307618} \cdot 0.52641946 \left(I_2\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) - 3.0\right)^{2}} \cdot 0.79432946 \left(I_2\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) - 3.0\right)^{2}}{144.92123413} + 0.31883195 J\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) J_3\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) - 0.0
    $$

![Footwear heel foam stress versus loading, best passing fit, without search checks](../assets/results/foam_new_heel_off_01_r01.webp)

The rational term requires nonzero denominators along the evaluation path.

### Simpler passing fit

**Run 1, model 10**

- 3 fitted energy coefficients
- Weighted MSE of 4.320221e-05 MPa²

| Fit score | Overall | Uniaxial |
| --- | ---: | ---: |
| $R^2$ | **0.99819** | 0.99819 |

$$
W(\mathbf F)=c_{1} J_3 J + c_{2} (I_2-3)^{2} + c_{3} (\bar I_1-3) e^{J^{3}}
$$

$$
\begin{aligned}c_{1}&=0.30086219,\qquad c_{2}=0.005652099551,\qquad c_{3}=0.05171290614\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=\frac{- \left(-1\right) 2.25196099 \cdot 3.22860026 \left(\bar I_1\bigl(\mathbf F\bigr) - 3.0\right) e^{\left(J\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr)\right)^{3}} + 0.7946685 \left(I_2\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) - 3.0\right)^{2}}{140.5970459} + 0.30086219 J\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) J_3\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) - 0.0
    $$

![Footwear heel foam stress versus loading, simpler passing fit, without search checks](../assets/results/foam_new_heel_off_10_r01.webp)

## Source and data preparation

**Original source:** [publication / dataset](https://doi.org/10.1007/s00366-026-02398-y). Compressible isotropic stress–stretch approximation of new-heel racing-shoe foam under tension and compression.

202 points total: 101 tension and 101 compression, with measured transverse stretches retained. The input consists of averaged curves from the selected `new_heel` region. The published shear / pre-compression conditions, further shoe regions, and specimen-level repeats are absent.

**Methodological caveat:** Fitting two averaged branches does not validate the shear response or generalization to other foam types, regions or loading rates.
