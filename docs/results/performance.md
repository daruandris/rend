# Runtime and post-search validation

The original benchmark used the `avx2ffma` build on a system with an AMD Ryzen 7 5800H with Radeon Graphics (8 physical cores, 16 hardware threads) and 8 GB of RAM.

Each mean and sample standard deviation in the first table uses the discovery times of five searches. Times are wall-clock hours for the search itself.

The current benchmark allows up to 5,000 generations with `target_mse=1e-4` (roughly $R^2=0.9999$ for unit weights on the same components), and a looser target such as `1e-2` or fewer allowed generations may end a search sooner.

| Dataset | With checks, mean ± SD (h) | Without checks, mean ± SD (h) | Post-search passes, with checks | Post-search passes, without checks |
|---|---:|---:|---:|---:|
| [Treloar rubber](treloar.md) | 1.700 ± 0.598 | 1.624 ± 0.170 | 77 / 77 | 59 / 59 |
| [Porcine skin](skin.md) | 3.687 ± 2.163 | 5.162 ± 3.701 | 88 / 96 | 125 / 151 |
| [Human myocardium](heart.md) | 8.259 ± 3.558 | 7.733 ± 4.400 | 162 / 173 | 198 / 205 |
| [Soft elastomer](soft_elastomer.md) | 3.585 ± 0.537 | 0.012 ± 0.003 | 57 / 57 | 28 / 28 |
| [Footwear heel foam](foam_new_heel.md) | 4.617 ± 3.893 | 1.700 ± 0.529 | 124 / 130 | 103 / 107 |
| [BCC beam lattice](bcc.md) | 5.434 ± 4.930 | 3.922 ± 2.437 | 119 / 119 | 107 / 115 |

Pass counts use returned model occurrences. Multiple searches may rediscover similar laws. See the [comparison figure](ablation.md#which-returned-models-pass-post-search-checks) for the calculation and the [benchmark protocol](methodology.md) for run settings.

Three Treloar searches with search checks (and same configuration) were rerun used the AVX512full build on an instance, that ran Windows Server 2022 x64 with an AMD EPYC 9R14 (Zen 4), 16 physical cores, 16 hardware threads, and 32 GiB of RAM. All three searches completed 5,000 generations.

| Benchmark | Mean (h) | SD (h) |
|---|---:|---:|
| **Treloar with AVX512full** | **0.335** | **0.023** |

The observed speedup was **5.08×** relative to the earlier 1.700 h mean.

