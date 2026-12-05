# BCC beam-lattice metamaterial

With search checks, all 119 returned models passed the sampled stress and tangent checks. Of those, 48 met the requirements for the full configured ranges.

## Fit and sampled checks

| Search configuration | Post-search passes / returned | Qualified / returned | Highest R² | Highest qualifying R² |
| --- | ---: | ---: | ---: | ---: |
| With search checks | 119/119 | 48/119 | 0.97457 | 0.96763 |
| Without search checks | 107/115 | 36/115 | 0.97830 | 0.97217 |

In each group, 71 models passed the required post-search checks and had incomplete sampled coverage of at least one configured range. The eight other exclusions in the group without search checks came from the reference-state check. All 115 models in that group passed the stress and tangent checks.

See the [benchmark protocol](methodology.md) for the search settings and sampled checks. See the [operator reference](../operators.md#mathematical-meaning) for the invariants used below.

The archived plots label stresses MPa. The input values are in kPa and the weighted MSE values are in kPa². See the [benchmark data coverage](methodology.md#data-coverage).

The supplied cubic axes are $\mathbf a_1=(1,0,0)$, $\mathbf a_2=(0,1,0)$ and $\mathbf a_3=(0,0,1)$.

The summary reports the highest unweighted score in each group. The highlighted best passing fit is selected by weighted MSE.

## With search checks

The candidate with the lowest weighted MSE was run 1, model 1. Its sampled applicability intervals did not cover the configured biaxial and volumetric ranges.

### Best passing fit

**Run 2, model 1**

- 7 fitted energy coefficients
- Weighted MSE of 0.001602174

| Fit score | Overall | Biaxial | Shear | Uniaxial | Volumetric |
| --- | ---: | ---: | ---: | ---: | ---: |
| $R^2$ | **0.96188** | 0.95938 | 0.49306 | 0.94648 | 0.98232 |

$$
W(\mathbf F)=c_{1} \bigl(\operatorname{softplus}\bigl(-c_{2},(I_1-3)\bigr)\bigr)^{2} + c_{1} \operatorname{softplus}\bigl(c_{3},(I_1-3)\bigr) + c_{4} \operatorname{softplus}\bigl(J_{2},- c_{5} J^{9} + c_{6} \left(J - 1\right)^{2} + c_{7}\bigr)
$$

$$
\begin{aligned}c_{1}&=0.241930858145,\qquad c_{2}=0.06216185,\qquad c_{3}=0.11538506\\ c_{4}&=0.64729291,\qquad c_{5}=0.174059567254,\qquad c_{6}=0.55147058\\ c_{7}&=0.0336014498659\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=0.64729291 \left(0.37375793 \left(\bigl(\operatorname{softplus}\bigl(-0.06216185,I_1\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) - 3.0\bigr)\bigr)^{2} + \operatorname{softplus}\bigl(0.11538506,I_1\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) - 3.0\bigr)\right) + \operatorname{softplus}\bigl(J_2\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr),0.55147058 \left(\left(J\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) - 1.0\right)^{2} - 0.31562802 \left(\bigl(J\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr)\bigr)^{3}\right)^{3} + 0.06093063\right)\bigr)\right) - 0.03099501692
    $$

![BCC beam lattice stress versus loading, best passing fit, with search checks](../assets/results/bcc_on_01_r02.webp)

### Simpler passing fit

**Run 5, model 10**

- 6 fitted energy coefficients
- Weighted MSE of 0.005354208

| Fit score | Overall | Biaxial | Shear | Uniaxial | Volumetric |
| --- | ---: | ---: | ---: | ---: | ---: |
| $R^2$ | **0.93428** | 0.96313 | -0.14618 | 0.92560 | 0.91476 |

$$
W(\mathbf F)=c_{1} J_{2} + \operatorname{softplus}\bigl(c_{2},(I_1-3)\bigr) + c_{3} \operatorname{softplus}\bigl(- c_{4} J + \operatorname{softplus}\bigl((I_1-3),c_{5}\bigr) + c_{4},c_{6}\bigr)
$$

$$
\begin{aligned}c_{1}&=0.303992226411,\qquad c_{2}=1.06787527,\qquad c_{3}=0.53539449\\ c_{4}&=0.44592699,\qquad c_{5}=0.06491158,\qquad c_{6}=0.08168707\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=- \left(-1\right) 0.53539449 \left(- \left(-0.5677911\right) J_2\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) + \operatorname{softplus}\bigl(- 0.44592699 \left(J\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) - 1.0\right) + \operatorname{softplus}\bigl(I_1\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) - 3.0,0.06491158\bigr),0.08168707\bigr)\right) + \operatorname{softplus}\bigl(1.06787527,I_1\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) - 3.0\bigr) - 1.128935218
    $$

![BCC beam lattice stress versus loading, simpler passing fit, with search checks](../assets/results/bcc_on_10_r05.webp)

## Without search checks

Run 5, model 1 had the lowest weighted MSE before selection. Its sampled uniaxial and biaxial intervals did not cover the full configured ranges.

### Best passing fit

**Run 5, model 3**

- 11 fitted energy coefficients
- Weighted MSE of 0.001320732

| Fit score | Overall | Biaxial | Shear | Uniaxial | Volumetric |
| --- | ---: | ---: | ---: | ---: | ---: |
| $R^2$ | **0.97169** | 0.95533 | 0.73368 | 0.98435 | 0.98979 |

$$
W(\mathbf F)=c_{1} \operatorname{softplus}\bigl(c_{2} \operatorname{softplus}\bigl(c_{3} - c_{4} J,c_{5} J_2 + c_{6} \operatorname{softplus}\bigl(c_{7},(I_1-3)\bigr) - c_{8} \operatorname{softplus}\bigl(c_{9} (I_2-3)^{2} + c_{10},J_7(\mathbf C,\mathbf a_2,\mathbf a_1,\mathbf a_3)-3\bigr)\bigr) + c_{11},(I_2-3)\bigr)
$$

$$
\begin{aligned}c_{1}&=0.35833293,\qquad c_{2}=4.5067687,\qquad c_{3}=0.23086321\\ c_{4}&=0.2439416393,\qquad c_{5}=0.48072848,\qquad c_{6}=0.416013276\\ c_{7}&=0.08997148,\qquad c_{8}=0.06179770715,\qquad c_{9}=0.18835151\\ c_{10}&=0.30214307,\qquad c_{11}=0.6480461019\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=\operatorname{softplus}\bigl(4.5067687 \operatorname{softplus}\bigl(0.6375075 \cdot 0.62123775 J\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) \left(-0.61594623\right) + 1.09758162,0.48072848 \left(0.69120973 \cdot 1.2519803 \left(\operatorname{softplus}\bigl(0.08997148,I_1\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) - 3.0\bigr) - 0.14854744 \operatorname{softplus}\bigl(\left(I_2\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) - 3.0\right)^{2} \cdot 0.18835151 + 0.30214307,J_7\bigl(\mathbf C\bigl(\mathbf F\bigr),\mathbf a_{2},\mathbf a_{1},\mathbf a_{3}\bigr) - 3.0\bigr)\right) + J_2\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr)\right) + 0.86671841\bigr) - 3.2580533,I_2\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) - 3.0\bigr) 0.35833293 - 0.3001870811
    $$

![BCC beam lattice stress versus loading, best passing fit, without search checks](../assets/results/bcc_off_03_r05.webp)

### Simpler passing fit

**Run 5, model 8**

- 8 fitted energy coefficients
- Weighted MSE of 0.001905036

| Fit score | Overall | Biaxial | Shear | Uniaxial | Volumetric |
| --- | ---: | ---: | ---: | ---: | ---: |
| $R^2$ | **0.95542** | 0.95620 | 0.48288 | 0.89856 | 0.98973 |

$$
W(\mathbf F)=c_{1} \operatorname{softplus}\bigl(c_{2} \operatorname{softplus}\bigl(c_{3} - c_{4} J,c_{5} J_2 + c_{6} \operatorname{softplus}\bigl(c_{7},(I_1-3)\bigr)\bigr) + c_{8},(I_2-3)\bigr)
$$

$$
\begin{aligned}c_{1}&=0.34831247,\qquad c_{2}=3.64516282,\qquad c_{3}=0.29156053\\ c_{4}&=0.3318330228,\qquad c_{5}=0.51496035,\qquad c_{6}=0.2802320605\\ c_{7}&=0.08671257,\qquad c_{8}=0.6221149415\end{aligned}
$$

??? note "Original exported equation"

    $$
    W_{\mathrm{raw}}(\mathbf F)=\operatorname{softplus}\bigl(3.64516282 \operatorname{softplus}\bigl(0.64570373 J\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) \left(-0.5139091\right) + 0.92605221,0.51496035 \left(J_2\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) + 0.54418182 \operatorname{softplus}\bigl(0.08671257,I_1\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) - 3.0\bigr)\right) + 0.63449168\bigr) - 1.69071054,I_2\bigl(\mathbf C\bigl(\mathbf F\bigr)\bigr) - 3.0\bigr) 0.34831247 - 0.2652388215
    $$

![BCC beam lattice stress versus loading, simpler passing fit, without search checks](../assets/results/bcc_off_08_r05.webp)

## Source and data preparation

**Original source:** [publication / dataset](https://doi.org/10.1007/s00466-020-01954-7). Homogenized effective constitutive response of a soft cubic lattice metamaterial, including multiple one-dimensional loading families.

653 reduced rows: uniaxial compression 53 / tension 101; equibiaxial compression 75 / tension 61; planar compression 14 / tension 101; shear 101; volumetric compression 69 / tension 78. Only selected diagonal normal and shear stress components are included, not the original full F/P/W tensor fields or held-out test1/2/3 sequences.

**Methodological caveat:** Lattice buckling and instability are structural phenomena, not necessarily violations of homogeneous constitutive ellipticity. Broad homogeneous stress and ellipticity scans require application-specific interpretation.
