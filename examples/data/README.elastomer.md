# Soft elastomer

Prepared input [`elastomer.csv`](elastomer.csv).

**Source.** The uncut specimen `c0mm_0.001s-1_Xi0.5_R1.csv` comes from [Moreno-Mateos and Steinmann's Zenodo deposit](https://zenodo.org/records/13301669).

**Source license.** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), as listed under Rights in the [Zenodo deposit](https://zenodo.org/records/13301669). Credit Miguel Angel Moreno-Mateos and Paul Steinmann, *Sideways and Forward Soft Fracture: Additional Information and Data* (2024), DOI `10.5281/zenodo.13301669`. Cite the associated paper as requested by the deposit.

**Preparation.** Retained the tensile loading prefix through peak force, excluding 22 later rows and 38 negative displacement or force pairs. Converted force/displacement to nominal stress in kPa and stretch, then took medians in 512 equal stretch bins.
