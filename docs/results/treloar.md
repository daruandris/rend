# Treloar vulcanized rubber

Both configurations found three-coefficient alternatives with almost the same pooled fit as their best passing models.

## Fit and sampled checks

| Search configuration | Returned models | Qualified / returned | Highest R² | Highest qualifying R² |
| --- | ---: | ---: | ---: | ---: |
| With search checks | 77 | 77/77 | 0.99948 | 0.99948 |
| Without search checks | 59 | 58/59 | 0.99929 | 0.99929 |

See the [benchmark protocol](methodology.md) for the search settings and sampled checks. See the [operator reference](../operators.md#mathematical-meaning) for the invariants used below.

The summary reports the highest unweighted score in each group. The highlighted best passing fit is selected by weighted MSE.

## With search checks

### Best passing fit

**Run 5, model 1**

- 7 fitted energy coefficients
- Weighted MSE of 0.0002151869 MPa²

| Fit score | Overall | Biaxial | Planar tension | Uniaxial |
| --- | ---: | ---: | ---: | ---: |
| $R^2$ | **0.99948** | 0.99975 | 0.99975 | 0.99927 |

$$
W(\mathbf F)=\left(\left((\bar I_1-3) + c_{1} e^{c_{2} (\bar I_1-3)}\right)^{3} + c_{3}\right) \left(c_{4} (\bar I_1-3) + \frac{c_{5} (\bar I_2-3)}{(\bar I_1-3) + c_{6}} + c_{7}\right)
$$

$$
\begin{aligned}c_{1}&=7.977513875\cdot 10^{-7},\qquad c_{2}=0.25492427,\qquad c_{3}=1470031.155\\ c_{4}&=1.039620391\cdot 10^{-7},\qquad c_{5}=1.197671623\cdot 10^{-7},\qquad c_{6}=3.01811266\\ c_{7}&=1.477944874\cdot 10^{-5}\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=0.49346429 \left(-0.5663625\right) \left(\left(\bar I_1\bigl(\mathbf F\bigr) - 3.0\right) \left(-0.60981876\right) - \frac{\bar I_2\bigl(\mathbf F\bigr) - 3.0}{1.42343044 \left(\bar I_1\bigl(\mathbf F\bigr) - 3.0 - -3.01811266\right)} - 86.69303894\right) \left(\frac{\left(\left(\bar I_1\bigl(\mathbf F\bigr) - 3.0\right) 0.07176178 + \frac{e^{0.25492427 \left(\bar I_1\bigl(\mathbf F\bigr) - 3.0 - -2.23152685\right) - 11.02858257}}{500.77648926}\right)^{3}}{605.83703613} + 0.89670652\right) - 21.72624969
    $$

![Treloar rubber stress versus loading, best passing fit, with search checks](../assets/results/treloar_on_01_r05.webp)

### Simpler passing fit

**Run 2, model 12**

- 3 fitted energy coefficients
- Weighted MSE of 0.006327429 MPa²

| Fit score | Overall | Biaxial | Planar tension | Uniaxial |
| --- | ---: | ---: | ---: | ---: |
| $R^2$ | **0.99678** | 0.98272 | 0.99063 | 0.99839 |

$$
W(\mathbf F)=c_{1} (\bar I_2-3) - c_{2} \sqrt{c_{3}-(\bar I_1-3)}
$$

$$
\begin{aligned}c_{1}&=0.0030412,\qquad c_{2}=2.394654512,\qquad c_{3}=63.61710739\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=- \sqrt{- 5.73437023 \left(\bar I_1\bigl(\mathbf F\bigr) - 63.61710739 - 3.0\right)} + 0.0030412 \left(\bar I_2\bigl(\mathbf F\bigr) - 3.0\right) - -19.09984398
    $$

![Treloar rubber stress versus loading, simpler passing fit, with search checks](../assets/results/treloar_on_12_r02.webp)

## Without search checks

### Best passing fit

**Run 1, model 1**

- 8 fitted energy coefficients
- Weighted MSE of 0.0004015751 MPa²

| Fit score | Overall | Biaxial | Planar tension | Uniaxial |
| --- | ---: | ---: | ---: | ---: |
| $R^2$ | **0.99891** | 0.99963 | 0.99952 | 0.99845 |

$$
W(\mathbf F)=c_{1} \sqrt{(\bar I_2-3) + c_{2}} + c_{3} e^{\sqrt{c_{4} (\bar I_1-3) + c_{5}}} + c_{6} e^{\sqrt{c_{7} (\bar I_1-3) + c_{8}}}
$$

$$
\begin{aligned}c_{1}&=0.1151608321,\qquad c_{2}=1.04111671,\qquad c_{3}=1.24971914\\ c_{4}&=0.08142623,\qquad c_{5}=0.4013831934,\qquad c_{6}=0.0008431472686\\ c_{7}&=1.14791477,\qquad c_{8}=1.284680653\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=- \left(-0.18501757\right) \left(- \left(-0.62243187\right) \sqrt{\bar I_2\bigl(\mathbf F\bigr) - 3.0 - -1.04111671} + 0.00455712 e^{\sqrt{\left(- (\bar I_1\bigl(\mathbf F\bigr) - 3.0) - 1.11914289\right) \left(-1.14791477\right)}}\right) + 1.24971914 e^{\sqrt{\left(- (\bar I_1\bigl(\mathbf F\bigr) - 3.0) - 4.92940903\right) \left(-0.08142623\right)}} - 2.474949837
    $$

![Treloar rubber stress versus loading, best passing fit, without search checks](../assets/results/treloar_off_01_r01.webp)

### Simpler passing fit

**Run 4, model 6**

- 3 fitted energy coefficients
- Weighted MSE of 0.006305211 MPa²

| Fit score | Overall | Biaxial | Planar tension | Uniaxial |
| --- | ---: | ---: | ---: | ---: |
| $R^2$ | **0.99679** | 0.98275 | 0.99072 | 0.99840 |

$$
W(\mathbf F)=c_{1} (\bar I_2-3) - c_{2} \sqrt{c_{3}-(\bar I_1-3)}
$$

$$
\begin{aligned}c_{1}&=0.00294658,\qquad c_{2}=2.394579293,\qquad c_{3}=63.61547434\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=- \sqrt{\left(513.88623047 - 8.07800674 \left(\bar I_1\bigl(\mathbf F\bigr) - 3.0\right)\right) 0.70982981} + 0.00294658 \left(\bar I_2\bigl(\mathbf F\bigr) - 3.0\right) - -19.09899902
    $$

![Treloar rubber stress versus loading, simpler passing fit, without search checks](../assets/results/treloar_off_06_r04.webp)

## Source and data preparation

**Original source:** [publication / dataset](https://doi.org/10.1039/TF9444000059). Incompressible isotropic rubber under uniaxial extension, equibiaxial extension, and planar tension (the source labels the third family `pure_shear`).

The benchmark uses 53 measurements of axial stretch and nominal stress across three loading modes. There are 25 uniaxial, 14 equibiaxial and 14 planar-tension points.

**Methodological caveat:** The three complementary loading modes constrain the same multiaxial fit.
