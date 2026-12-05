# BCC lattice

Prepared input [`bcc.csv`](bcc.csv).

**Source.** Fernández et al., [CPShub lattice simulation tables](https://github.com/CPShub/sim-data/tree/master/data/soft_beam_lattice_metamaterials/data), the five `BCC_*.txt` loading tables.

**Source license.** [CC BY 4.0](https://github.com/CPShub/sim-data/blob/master/LICENSE.txt).

**Preparation.** Projected 653 source rows to diagonal stretch/stress, simple shear and volumetric inputs. Converted nominal stress from Pa to kPa and used mean Cauchy pressure for volumetric rows. Split compression and tension tags while preserving table order.
