# Rend — discover hyperelastic material laws

[Documentation](https://daruandris.github.io/rend/) · [Releases](https://github.com/daruandris/rend/releases)

Rend is a **physics-constrained symbolic regression for material model discovery and calibration.** It discovers hyperelastic constitutive equations directly from experimental stress–deformation data. It searches for both the mathematical structure and the coefficients of the strain-energy function. The search balances fit accuracy, symbolic complexity, and sampled physical admissibility. Reports show the equations alongside experimental fits, numerical verification results, and sampled applicability ranges.

This repository contains the Python API, documentation, examples, and coding-agent skills. Windows wheels bundle the precompiled Rust `rsr` search engine. `rsr` uses strongly typed symbolic regression, SIMD vectorization, automatic differentiation, and L-BFGS coefficient optimization.

## Features

- Five material profiles covering isotropy, fiber anisotropy, fiber dispersion, and cubic symmetry.
- Uniaxial, biaxial, planar, shear, and volumetric measurements.
- Discovery and calibration of strain-energy functions, with optional search-time stability checks.
- Independent constitutive and finite-element verification, sampled applicability ranges, and interactive HTML reports.
- Solver-neutral material JSON and generated Fortran for Abaqus UHYPER and CalculiX ABAQUSNL UMAT on supported material profiles.

## Installation

Download a Windows x86-64 wheel for Python 3.11 or newer from [Releases](https://github.com/daruandris/rend/releases).

| Build | CPU requirements |
|---|---|
| `avx2` | AVX2 |
| `avx2fma` | AVX2 and FMA |
| `avx512f` | AVX-512F and FMA |
| `avx512full` | AVX-512F, DQ, BW, and VL, plus FMA |

Install one variant with pip from the directory containing the downloaded wheel.

```powershell
python -m pip install ".\rend-0.1.0+avx2fma-py3-none-win_amd64.whl"
```

See the [installation guide](https://daruandris.github.io/rend/usage/) for CPU selection, first run, and troubleshooting.

## Documentation

- [Data preparation](https://daruandris.github.io/rend/csv/) and [material profiles and configuration](https://daruandris.github.io/rend/configuration/)
- [Mathematics](https://daruandris.github.io/rend/mathematics/) and [operators](https://daruandris.github.io/rend/operators/)
- [Validation](https://daruandris.github.io/rend/validation/), [reports and material JSON](https://daruandris.github.io/rend/outputs/), and [solver integration](https://daruandris.github.io/rend/solver-integration/)
- [Six example workflows](https://daruandris.github.io/rend/examples/) and [benchmark results](https://daruandris.github.io/rend/results/)
- [Python API reference](https://daruandris.github.io/rend/api-reference/)

## AI-assisted integration

The Python API and [coding-agent skills](https://github.com/daruandris/rend/tree/main/skills) support data preparation, workflow automation, model verification, and solver adapter development. See the [AI-assisted workflow guide](https://daruandris.github.io/rend/ai-assisted-workflow/) for the available skills.

## Scope

Rend calibrates on the full supplied experimental dataset. Fit metrics describe agreement with those measurements. The physical and numerical checks sample admissibility and computational behavior over selected states. Predictive accuracy outside the calibration data and global stability require independent evidence.

Rend focuses on hyperelasticity. Viscoelasticity, damage, fatigue, plasticity, and other history-dependent responses are outside its scope.

## Licensing

The Python package and RSR executable use [PolyForm Noncommercial 1.0.0](https://github.com/daruandris/rend/blob/main/LICENSE.MD), meaning Rend is free to use for universities, educational institutions, public research organizations, and other permitted noncommercial purposes. See [commercial licensing](https://github.com/daruandris/rend/blob/main/COMMERCIAL.md) for inquiries. Original example scripts and coding-agent skills are MIT licensed, and Rend-authored documentation is CC BY 4.0. Generated equations, material JSON, and Fortran use the separate [permissive output terms](https://github.com/daruandris/rend/blob/main/OUTPUT-LICENSE.md) for Rend-controlled rights.

See [Licensing](https://github.com/daruandris/rend/blob/main/LICENSING.md) for the scope of each license, [Third-party notices](https://github.com/daruandris/rend/blob/main/THIRD_PARTY_NOTICES.txt) for dependencies, and the [dataset register](https://github.com/daruandris/rend/blob/main/examples/data/README.md) for source rights.
