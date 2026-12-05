# Treloar rubber

Prepared input [`treloar.csv`](treloar.csv).

**Source.** Wei Wang, Yang Liu and Zongwu Xie, *A Modified Constitutive Model for Isotropic Hyperelastic Polymeric Materials and Its Parameter Identification*, Polymers 15(15), 3172 (2023). This example uses the authors' resampled `Large deformation` sheet in `Treloar.xlsx`. [Open-access article and supplementary materials](https://pmc.ncbi.nlm.nih.gov/articles/PMC10421088/) · [Original Treloar paper](https://doi.org/10.1039/TF9444000059).

**License.** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), with attribution to Wang, Liu and Xie and the modifications described here.

**Preparation.** The CSV retains all 80 rows per mode. It converts nominal strain to stretch using `1 + strain`, retains nominal stress in MPa and writes numerical values to 12 significant digits. Equibiaxial rows use equal in-plane stretches and stresses. Pure shear is stored as planar tension with an axial nominal stress. The CSV has 240 rows.
