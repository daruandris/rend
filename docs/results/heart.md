# Human myocardial tissue

The compact model found without search checks has higher pooled $R^2$ than the minimum-weighted-MSE passing model from the same configuration. These criteria weight residuals differently. The unresolved biaxial axis mapping makes both configurations provisional.

## Fit and sampled checks

| Search configuration | Returned models | Qualified / returned | Highest R² | Highest qualifying R² |
| --- | ---: | ---: | ---: | ---: |
| With search checks | 173 | 128/173 | 0.97189 | 0.97189 |
| Without search checks | 205 | 70/205 | 0.97363 | 0.96436 |

See the [benchmark protocol](methodology.md) for the search settings and sampled checks. See the [operator reference](../operators.md#mathematical-meaning) for the invariants used below.

The summary reports the highest unweighted score in each group. The highlighted best passing fit is selected by weighted MSE.

## With search checks

### Best passing fit

**Run 5, model 1**

- 6 fitted energy coefficients
- Weighted MSE of 0.04821241 kPa²

| Fit score | Overall | Biaxial | Shear |
| --- | ---: | ---: | ---: |
| $R^2$ | **0.97188** | 0.96331 | 0.99076 |

$$
W(\mathbf F)=e^{c_{1} (\bar I_1-3) + (\bar I_2-3) \left((I_4(\mathbf C,\mathbf a_3)-1) - c_{2}\right) \left((I_5(\mathbf C,\mathbf a_3)-1) + c_{3} (I_4^*(\mathbf C,\mathbf a_1,0.000156)-1)\right) + \left(c_{4} (I_4(\mathbf C,\mathbf a_3)-1)^{2} \left(\left(c_{5} (I_4(\mathbf C,\mathbf a_1)-1) - c_{6}\right)^{2} + 1\right) + c_{4} (\bar I_1-3)\right) (I_5^*(\mathbf C,\mathbf a_1,0.232266)-1)}
$$

$$
\begin{aligned}c_{1}&=0.45784071,\qquad c_{2}=1.34703064,\qquad c_{3}=3.60012221\\ c_{4}&=4.47624779,\qquad c_{5}=7.49968433,\qquad c_{6}=0.85668957\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=e^{\left(\bar I_1\bigl(\mathbf F\bigr) - 3.0\right) 0.45784071 + \left(\bar I_2\bigl(\mathbf F\bigr) - 3.0\right) \left(3.60012221 \left(I_4^*\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{1},0.000156\bigr) - 1.0\right) + I_5\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{3}\bigr) - 1.0\right) \left(I_4\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{3}\bigr) - 1.34703064 - 1.0\right) + 4.47624779 \left(I_5^*\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{1},0.232266\bigr) - 1.0\right) \left(\left(\left(7.49968433 \left(I_4\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{1}\bigr) - 1.0\right) - 0.85668957\right) \left(I_4\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{3}\bigr) - 1.0\right)\right)^{2} + \left(I_4\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{3}\bigr) - 1.0\right)^{2} + \bar I_1\bigl(\mathbf F\bigr) - 3.0\right)} - 1.0
    $$

![Human myocardium stress versus loading, best passing fit, with search checks](../assets/results/heart_on_01_r05.webp)

### Simpler passing fit

**Run 3, model 7**

- 4 fitted energy coefficients
- Weighted MSE of 0.0777375 kPa²

| Fit score | Overall | Biaxial | Shear |
| --- | ---: | ---: | ---: |
| $R^2$ | **0.95688** | 0.94233 | 0.98896 |

$$
W(\mathbf F)=c_{1} (I_4(\mathbf C,\mathbf a_3)-1)^{2} \left((I_5^*(\mathbf C,\mathbf a_1,0.212123)-1)\right)^{2} + c_{2} e^{(\bar I_2-3) \left(\left(c_{3} - (\bar I_2-3)\right) \left((I_4(\mathbf C,\mathbf a_2)-1) + I_8(\mathbf C,\mathbf a_2,\mathbf a_1)\right)^{2} + c_{4}\right)}
$$

$$
\begin{aligned}c_{1}&=28.57102202,\qquad c_{2}=0.17298158,\qquad c_{3}=2.56424999\\ c_{4}&=4.43354416\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=\left(\left(\left(I_5^*\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{1},0.212123\bigr) - 1.0\right) 12.8517704 \left(I_4\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{3}\bigr) - 1.0\right)\right)^{2} + e^{\left(2.56424999 - \left(\bar I_2\bigl(\mathbf F\bigr) - 3.0\right)\right) \left(\bar I_2\bigl(\mathbf F\bigr) - 3.0\right) \left(I_4\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{2}\bigr) + I_8\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{2},\mathbf a_{1}\bigr) - I_8^0\bigl(\mathbf a_{2},\mathbf a_{1}\bigr) - 1.0\right)^{2} + \left(\bar I_2\bigl(\mathbf F\bigr) - 3.0\right) 4.43354416}\right) 0.17298158 - 0.1729815751
    $$

![Human myocardium stress versus loading, simpler passing fit, with search checks](../assets/results/heart_on_07_r03.webp)

## Without search checks

Run 4, model 1 had the lowest weighted MSE before selection. Its sampled biaxial interval covered only part of the configured range.

### Best passing fit

**Run 4, model 11**

- 5 fitted energy coefficients
- Weighted MSE of 0.06247395 kPa²

| Fit score | Overall | Biaxial | Shear |
| --- | ---: | ---: | ---: |
| $R^2$ | **0.95922** | 0.95167 | 0.97575 |

$$
W(\mathbf F)=e^{(I_5(\mathbf C,\mathbf a_1)-1)^{2} \left((I_5(\mathbf C,\mathbf a_3)-1) - c_{1}\right)^{2} + (\bar I_1-3) \left(\left((I_5(\mathbf C,\mathbf a_3)-1) - c_{2}\right)^{2} \left((\bar I_1-3) + c_{3} (I_5^*(\mathbf C,\mathbf a_2,0.114193)-1)\right)^{2} + \left((I_5(\mathbf C,\mathbf a_3)-1) + c_{4}\right) (I_5^*(\mathbf C,\mathbf a_1,0.298008)-1) + c_{5}\right)}
$$

$$
\begin{aligned}c_{1}&=0.19276145,\qquad c_{2}=0.54168487,\qquad c_{3}=1.98072958\\ c_{4}&=1.1892358,\qquad c_{5}=0.62577081\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=e^{\left(\left(I_5^*\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{1},0.0\bigr) - 1.0\right) \left(I_5\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{3}\bigr) - 1.0 - 0.19276145\right)\right)^{2} + \left(\bar I_1\bigl(\mathbf F\bigr) - 3.0\right) \left(\left(\left(- (\bar I_1\bigl(\mathbf F\bigr) - 3.0) - 1.98072958 \left(I_5^*\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{2},0.114193\bigr) - 1.0\right)\right) \left(I_5\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{3}\bigr) - 1.0 - 0.54168487\right)\right)^{2} + \left(I_5^*\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{1},0.298008\bigr) - 1.0\right) \left(I_5\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{3}\bigr) - 1.0 - 0.94364393 + 2.13287973\right) + 0.62577081\right)} - 1.0
    $$

![Human myocardium stress versus loading, best passing fit, without search checks](../assets/results/heart_off_11_r04.webp)

### Simpler passing fit

**Run 2, model 12**

- 4 fitted energy coefficients
- Weighted MSE of 0.0687463 kPa²

| Fit score | Overall | Biaxial | Shear |
| --- | ---: | ---: | ---: |
| $R^2$ | **0.96436** | 0.96124 | 0.97110 |

$$
W(\mathbf F)=\left(c_{1} (\bar I_1-3) + c_{2} \left((I_5(\mathbf C,\mathbf a_3)-1) - \left((I_5(\mathbf C,\mathbf a_2)-1) + c_{3}\right) (I_5^*(\mathbf C,\mathbf a_2,0.263269)-1)\right)^{2} \left(c_{4} (I_4(\mathbf C,\mathbf a_1)-1)^{2} (I_5(\mathbf C,\mathbf a_1)-1) + (\bar I_2-3)\right)\right) e^{2 (\bar I_1-3)}
$$

$$
\begin{aligned}c_{1}&=0.788068,\qquad c_{2}=1.185017867,\qquad c_{3}=0.45769256\\ c_{4}&=8.105796595\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=\left(e^{\bar I_1\bigl(\mathbf F\bigr) - 3.0}\right)^{2} \left(\left(- \left(I_5^*\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{2},0.263269\bigr) - 1.0\right) \left(I_5\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{2}\bigr) - 1.0 + 0.45769256\right) + I_5\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{3}\bigr) - 1.0\right)^{2} \cdot 1.50370002 \left(\left(\left(I_4\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{1}\bigr) - 1.0\right) \left(-2.84706807\right)\right)^{2} \left(I_5\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{1}\bigr) - 1.0\right) + \bar I_2\bigl(\mathbf F\bigr) - 3.0\right) + \bar I_1\bigl(\mathbf F\bigr) - 3.0\right) 0.788068 - 0.0
    $$

![Human myocardium stress versus loading, simpler passing fit, without search checks](../assets/results/heart_off_12_r02.webp)

## Source and data preparation

**Original source:** [publication / dataset](https://doi.org/10.1016/j.cma.2024.117078). Incompressible anisotropic dispersive myocardium with six oriented shear curves and five biaxial curves.

120 rows: six shear tags of 11 samples each plus biaxial tags (11,11,11,10,11). The supplied conversion truncates measured branches after nonmonotonic stress decreases. Stresses remain in kPa. The supplied f/s/n directions are $\mathbf a_1=(1,0,0)$, $\mathbf a_2=(0,1,0)$ and $\mathbf a_3=(0,0,1)$, respectively.

**Methodological caveat:** the benchmark job warns that the physical fiber–normal biaxial stretches may have been mapped to Rend’s first two tensor axes; this is unresolved. These results are provisional, even when the sampled numerical checks pass.
