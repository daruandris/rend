# Sources and comparison policy

| Case | Primary source or data repository | Type of comparison |
|---|---|---|
| Treloar rubber | [Treloar, *Trans. Faraday Soc.* 1944](https://doi.org/10.1039/TF9444000059), [Kaggle](https://www.kaggle.com/datasets/swordfisho/treolar-dataset) | Fit to the digitized uniaxial, equibiaxial and planar-tension measurements |
| Porcine skin | [Linka et al., *CMAME* 2023](https://doi.org/10.1016/j.cma.2023.116007), [CANN datasets](https://github.com/LivingMatterLab/CANN/tree/main/SKIN) | Published sparse constitutive discovery vs this transformed biaxial subset |
| Heart | [CANN cardiac paper, *CMAME* 2024](https://doi.org/10.1016/j.cma.2024.117078), [CANN datasets](https://github.com/LivingMatterLab/CANN/tree/main/HEART), [Sommer et al. 2015 shear measurements](https://pubmed.ncbi.nlm.nih.gov/25707595/) | Published four-/eight-term models; reduced/truncated mixed loading sample and unresolved biaxial axes |
| Soft elastomer | [Moreno-Mateos and Steinmann, *npj Computational Materials* 2024](https://doi.org/10.1038/s41524-024-01489-y), [associated deposited data](https://zenodo.org/records/13301669) | One smoothed pre-peak tensile specimen; no paper-matched benchmark metric |
| Footwear foam | [*Discovering the mechanics of ultra-low density elastomeric foams in elite-level racing shoes* (2026)](https://doi.org/10.1007/s00366-026-02398-y), [preprint](https://arxiv.org/abs/2602.12694), [CANN datasets](https://github.com/LivingMatterLab/CANN/tree/main/FOAM) | Only one region's two mean tensile/compressive branches, not full paper tests |
| BCC lattice | [Fernández et al., *Computational Mechanics*](https://doi.org/10.1007/s00466-020-01954-7), [simulation data](https://github.com/CPShub/sim-data) | Reduced diagonal / shear / pressure observations, not original full tensor or held-out test sets |

Comparing published R² to Rend R² requires matching stress definitions, loading modes, filtering, normalization, train/test splits and weightings.

