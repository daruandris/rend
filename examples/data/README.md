# Example dataset sources and licenses

| Prepared CSV | Source and preparation | License |
| --- | --- | --- |
| [bcc.csv](bcc.csv) | [Fernández et al., CPShub BCC lattice](README.bcc.md) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| [elastomer.csv](elastomer.csv) | [Moreno-Mateos and Steinmann, Zenodo](README.elastomer.md) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| [treloar.csv](treloar.csv) | [Wang, Liu and Xie, resampled Treloar curves](README.treloar.md) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| [fiber_composit.csv](fiber_composit.csv) | [Synthetic fiber composite](README.fiber_composit.md) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| [reinforced_membran.csv](reinforced_membran.csv) | [Synthetic reinforced membrane](README.reinforced_membran.md) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| [foam.csv](foam.csv), [foam_mid.csv](foam_mid.csv) | [Synthetic compressible foam A](README.foam.md), [synthetic compressible foam B](README.foam_mid.md) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |

Run `python scripts/generate_example_data.py` from the repository root to regenerate the four synthetic CSVs. The generator uses analytic material laws and reads no experimental data. For reuse, credit the source authors and note the adaptations listed for the CSV.
