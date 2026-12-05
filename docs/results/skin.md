# Porcine skin

The strongest raw fit came from the search without the optional checks. Its sampled biaxial interval covered only part of the configured range. Both configurations produced two-coefficient alternatives with pooled $R^2$ above 0.94.

## Fit and sampled checks

| Search configuration | Returned models | Qualified / returned | Highest R² | Highest qualifying R² |
| --- | ---: | ---: | ---: | ---: |
| With search checks | 96 | 82/96 | 0.96463 | 0.96463 |
| Without search checks | 151 | 71/151 | 0.97703 | 0.96163 |

See the [benchmark protocol](methodology.md) for the search settings and sampled checks. See the [operator reference](../operators.md#mathematical-meaning) for the invariants used below.

The summary reports the highest unweighted score in each group. The highlighted best passing fit is selected by weighted MSE.

## With search checks

### Best passing fit

**Run 3, model 1**

- 9 fitted energy coefficients
- Weighted MSE of 0.0002834361 MPa²

| Fit score | Overall | Biaxial |
| --- | ---: | ---: |
| $R^2$ | **0.96463** | 0.96463 |

$$
W(\mathbf F)=\left(\left(\left((I_4(\mathbf C,\mathbf a_1)-1)^{3} + c_{1}\right) \left(c_{2} (\bar I_1-3)^{2} + \left(\left(- c_{3} (I_5(\mathbf C,\mathbf a_1)-1) (\bar I_2-3) + e^{(\bar I_2-3)^{2}}\right)^{2} - c_{4}\right)^{3} + \left(\left(c_{5} (I_5(\mathbf C,\mathbf a_1)-1) (\bar I_2-3) + e^{(\bar I_2-3)^{2}}\right)^{2} - c_{6}\right)^{3} + c_{7}\right) - c_{8}\right)^{3} - c_{9}\right)^{3}
$$

$$
\begin{aligned}c_{1}&=1.20393419,\qquad c_{2}=0.97569114,\qquad c_{3}=1.51160836\\ c_{4}&=0.88710672,\qquad c_{5}=0.9840607,\qquad c_{6}=1.2248131\\ c_{7}&=0.80295372,\qquad c_{8}=0.12515973,\qquad c_{9}=0.3809852\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=\left(\left(\left(\left(I_4\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{1}\bigr) - 1.0\right)^{3} - -1.20393419\right) \left(\left(\left(\left(I_5\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{1}\bigr) - 1.0\right) \left(-1.51160836\right) \left(\bar I_2\bigl(\mathbf F\bigr) - 3.0\right) + e^{\left(\bar I_2\bigl(\mathbf F\bigr) - 3.0\right) \left(\bar I_2\bigl(\mathbf F\bigr) - 3.0\right)}\right)^{2} - 0.88710672\right)^{3} + \left(\left(\left(\bar I_2\bigl(\mathbf F\bigr) - 3.0\right) 0.9840607 \left(I_5\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{1}\bigr) - 1.0\right) + e^{\left(\bar I_2\bigl(\mathbf F\bigr) - 3.0\right) \left(\bar I_2\bigl(\mathbf F\bigr) - 3.0\right)}\right)^{2} - 1.2248131\right)^{3} + 0.97569114 \left(\bar I_1\bigl(\mathbf F\bigr) - 3.0\right)^{2} + 0.80295372\right) - 0.12515973\right)^{3} - 0.3809852\right)^{3} - 0.00685557304
    $$

![Porcine skin stress versus loading, best passing fit, with search checks](../assets/results/skin_on_01_r03.webp)

### Simpler passing fit

**Run 3, model 4**

- 2 fitted energy coefficients
- Weighted MSE of 0.0004913784 MPa²

| Fit score | Overall | Biaxial |
| --- | ---: | ---: |
| $R^2$ | **0.94506** | 0.94506 |

$$
W(\mathbf F)=c_{1} (I_5(\mathbf C,\mathbf a_1)-1)^{3} + c_{2} (\bar I_1-3)^{2}
$$

$$
\begin{aligned}c_{1}&=0.02899973589,\qquad c_{2}=0.68310088\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=\left(\left(\left(I_5\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{1}\bigr) - 1.0\right) 0.34884813\right)^{3} + \left(\bar I_1\bigl(\mathbf F\bigr) - 3.0\right)^{2}\right) 0.68310088 - 0.0
    $$

![Porcine skin stress versus loading, simpler passing fit, with search checks](../assets/results/skin_on_04_r03.webp)

## Without search checks

Run 3, model 1 had the lowest weighted MSE before selection. Its sampled biaxial interval covered only part of the configured range.

### Best passing fit

**Run 3, model 14**

- 6 fitted energy coefficients
- Weighted MSE of 0.0003172609 MPa²

| Fit score | Overall | Biaxial |
| --- | ---: | ---: |
| $R^2$ | **0.96163** | 0.96163 |

$$
W(\mathbf F)=\ln{\left(c_{1} \left((I_{4,\mathrm{act}}(\mathbf C,\mathbf a_1)-1)^{2} + c_{2} (\bar I_1-3)\right) \left((I_{4,\mathrm{act}}(\mathbf C,\mathbf a_1)-1)^{2} + (\bar I_1-3) \left(\left((I_{4,\mathrm{act}}(\mathbf C,\mathbf a_1)-1) - c_{3} (\bar I_2-3)\right) \left(- c_{4} (\bar I_2-3) - c_{5}\right) + c_{6}\right)\right) + 1 \right)}
$$

$$
\begin{aligned}c_{1}&=0.7747044255,\qquad c_{2}=0.37978533,\qquad c_{3}=0.91770756\\ c_{4}&=16.89405509,\qquad c_{5}=1.088716472,\qquad c_{6}=1.50536621\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=\ln{\left(\left(\left(\bar I_1\bigl(\mathbf F\bigr) - 3.0\right) 0.37978533 + \left(I_{4,\mathrm{act}}\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{1}\bigr) - 1.0\right)^{2}\right) \left(\left(\left(\left(\bar I_2\bigl(\mathbf F\bigr) - 3.0\right) \left(-6.18169975\right) - 0.39837199\right) 2.73291421 \left(\left(\bar I_2\bigl(\mathbf F\bigr) - 3.0\right) \left(-0.91770756\right) + I_{4,\mathrm{act}}\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{1}\bigr) - 1.0\right) + 1.50536621\right) \left(\bar I_1\bigl(\mathbf F\bigr) - 3.0\right) + \left(I_{4,\mathrm{act}}\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{1}\bigr) - 1.0\right)^{2}\right) + 1.29081488 \right)} - 0.2552736998
    $$

![Porcine skin stress versus loading, best passing fit, without search checks](../assets/results/skin_off_14_r03.webp)

### Simpler passing fit

**Run 4, model 23**

- 2 fitted energy coefficients
- Weighted MSE of 0.0004715831 MPa²

| Fit score | Overall | Biaxial |
| --- | ---: | ---: |
| $R^2$ | **0.94629** | 0.94629 |

$$
W(\mathbf F)=c_{1} (I_{4,\mathrm{act}}(\mathbf C,\mathbf a_1)-1)^{3} + c_{2} (\bar I_1-3)^{2}
$$

$$
\begin{aligned}c_{1}&=0.42334202,\qquad c_{2}=0.6764345574\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=\left(1.59784412 \left(\bar I_1\bigl(\mathbf F\bigr) - 3.0\right)^{2} + \left(I_{4,\mathrm{act}}\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{1}\bigr) - 1.0\right)^{3}\right) 0.42334202 - 0.0
    $$

![Porcine skin stress versus loading, simpler passing fit, without search checks](../assets/results/skin_off_23_r04.webp)

## Source and data preparation

**Original source:** [publication / dataset](https://doi.org/10.1016/j.cma.2023.116007). Anisotropic incompressible pig-skin biaxial extension from the CANN skin data family.

402 experimental rows retained across five branches (73, 76, 81, 101, 71). The supplied original Cauchy stresses were converted componentwise to nominal PK1 stresses by $P_{ii}=\sigma_{ii}/\lambda_i$ under diagonal incompressible kinematics; both measured components are retained. A single collagen direction $(0,1,0)$ is fixed rather than optimized.

The benchmark supplies one reference fiber direction, $\mathbf a_1=(0,1,0)$. Interpret the fit in that orientation and check the residuals for individual loading branches.
