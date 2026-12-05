# Public Python API

Import the main configuration and fitting classes from `rend`. The export section also describes helpers in `rend.json_interchange`.

## `MaterialRegressor` constructor

```python
from rend import (
    MaterialRegressor,
    MaterialProfile,
    StressUnit,
    ValidationRanges,
    DeformationRange,
    SearchPhysicsChecks,
    StrongEllipticityCheck,
    PostSearchChecks,
    ConstitutiveChecks,
    FEChecks,
)

regressor = MaterialRegressor(
    csv_path="tests.csv",
    profile=MaterialProfile.INCOMPRESSIBLE_ANISOTROPIC,
    material_directions=((1.0, 0.0, 0.0),),
    stress_unit=StressUnit.MPA,
    max_generations=500,
    target_mse=1e-3,
    validation_ranges=ValidationRanges(
        uniaxial=DeformationRange(1.0, 1.7),
        biaxial=None,
        planar=None,
        shear=DeformationRange(-0.3, 0.3),
    ),
    search_checks=SearchPhysicsChecks(
        strong_ellipticity=StrongEllipticityCheck(step=0.04),
        reference_stability=True,
    ),
    post_search_checks=PostSearchChecks(
        constitutive=ConstitutiveChecks(max_states=30),
        fe=FEChecks(kinematic=True, robustness=True),
    ),
    edge_weighting=None,  # Default: no beginning/end emphasis
    group_weighting=None,  # Default: unweighted curves
)
result = regressor.run()
```

### Required keyword-only arguments

| Argument | Type | Meaning |
|---|---|---|
| `csv_path` | `str \| Path` | Input measurements (see the [CSV specification](csv.md)) |
| `profile` | `MaterialProfile` | Material symmetry/compressibility and operator preset |
| `stress_unit` | `StressUnit` | Stress-unit label without rescaling data |
| `max_generations` | `int` | Maximum evolution generations |
| `target_mse` | positive `float` | Dimensionless threshold. The weighted full-dataset MSE must be at most `target_mse` times the unweighted Rust target variance. [Fit metrics](mathematics.md#how-the-fit-is-scored). |
| `validation_ranges` | `ValidationRanges` | Rust screening path intervals, also used as post-search representative load settings |

### Optional keyword-only arguments

| Argument | Default | Meaning |
|---|---|---|
| `search_checks` | `None` | `SearchPhysicsChecks`: optional Rust search-time physical acceptance criteria |
| `post_search_checks` | `None` | `PostSearchChecks`: optional post-search Python constitutive and FEM verification |
| `material_directions` | `()` | Fiber axes for incompressible anisotropic and dispersive profiles, orthonormal lattice axes for cubic symmetry, and no directions for isotropic profiles |
| `edge_weighting` | `None` | Optional head/tail emphasis, not enabled by default |
| `group_weighting` | `None` | Optional mode/tag weights or group balancing (unit weights by default) |
| `name` | `"unnamed"` | Report/run label |
| `verbose` | `False` | Periodic generation updates in the console |
| `live_plot` | `False` | Interactive live plot |
| `export_json` | `False` | Solver-neutral material JSON export |
| `export_uhyper` | `False` | Restricted isotropic Abaqus source export |
| `export_calculix_umat` | `False` | Compressible isotropic CalculiX ABAQUSNL source export |

### Entry-point methods

| Call | Returns | Purpose |
|---|---|---|
| `MaterialRegressor(...)` | `MaterialRegressor` | Validate configuration and prepare a discovery run. |
| `MaterialRegressor.advanced(search=SearchConfig(...), **kwargs)` | `MaterialRegressor` | Customize search budgets/operators without changing the validation phases. |
| `regressor.run()` | `DiscoveryResult` | CSV preflight → Rust search → Python checks → HTML report/optional exports. |

The compiled Rust executable is loaded only from the installed wheel (`rend/_bin/rsr.exe`). Each run writes `results/<name>_<timestamp>/result.html` and requested exports into the same directory.

Configure numerical verification through `post_search_checks` and optional Rust physics screening through `search_checks`. Pass reference fiber or lattice directions using `material_directions`, as shown above.

::: rend.api.MaterialRegressor
    options:
      members: [advanced, run]
      merge_init_into_class: true
      separate_signature: true
      show_signature_annotations: true
      show_source: false

## Phase 2: optional Rust search-time physics

### `SearchPhysicsChecks`

`SearchPhysicsChecks(strong_ellipticity=None, reference_stability=False)` configures optional physical requirements at Rust candidate admission and final Rust validation. Its absence does not disable the mandatory Rust numerical/reference screening.

::: rend.config.SearchPhysicsChecks
    options:
      show_source: false
      show_signature: true

### `StrongEllipticityCheck`

`StrongEllipticityCheck(step=0.04)` uses `0.005 ≤ step ≤ 0.15` for numerical rank-one curvature probes. The step is not a deformation range. `reference_stability` instead uses a separate, fixed internal Hessian step. See [physical interpretation](validation.md#2-optional-search-time-rust-physics-checks).

::: rend.config.StrongEllipticityCheck
    options:
      show_source: false
      show_signature: true

## Phase 3: optional post-search verification

### `PostSearchChecks`

`PostSearchChecks(constitutive=None, fe=None)` never changes the accepted Rust Pareto front. `None` disables only the corresponding optional group. Float64 audit and applicability scan remain mandatory.

::: rend.api.PostSearchChecks
    options:
      show_source: false
      show_signature: true

### `ConstitutiveChecks` and verifier

`ConstitutiveChecks(stress=True, tangent=True, objectivity=True, stress_covariance=True, material_symmetry=True, reference=True, domain=True, relative_tolerance=0.02, absolute_tolerance=1e-5, step=2e-4, max_states=18)`. Individual results contain `passed` (`True`/`False`/`None`), `detail`, `max_error` and `samples`. For arbitrary multi-axis anisotropy, symmetry may be `None` when no nontrivial symmetry can be deduced. This does not count as a pass. State sampling is balanced across enabled families.

::: rend.constitutive.ConstitutiveChecks
    options:
      show_source: false
      show_signature: true

::: rend.constitutive.ConstitutiveVerifier
    options:
      members: [verify]
      show_source: false

### `FEChecks`

`FEChecks(kinematic=True, robustness=True, benchmark=False, convergence=False)`. At least one stage must be enabled if an instance is supplied. `PostSearchChecks(fe=None)` disables the entire optional FEM stage. See [numerical FE details](validation.md#3c-optional-finite-element-checks-fechecks).

::: rend.config.FEChecks
    options:
      show_source: false
      show_signature: true

## Input profiles, ranges and weights

`DeformationRange(min, max)` defines inclusive numerical limits. `ValidationRanges` stores `uniaxial`, `biaxial`, `planar`, `shear` and optional `volumetric`, and exposes `validate(profile)`, `values()` and `as_rust()` for inspection/serialization. The planar interval controls representative stretch-ratio probes in tension and compression. See [where these shared ranges apply](configuration.md#search-configuration).

`EdgeWeighting` explicitly enables head/tail emphasis, with defaults `head_fraction=0.05`, `head_multiplier=5`, `tail_fraction=0.05`, `tail_multiplier=5`. Both `edge_weighting` and `group_weighting` default to `None` at the constructor. `GroupWeighting` supports `mode_weights`, `tag_weights` and mutually exclusive `balance_tags`.

::: rend.config.MaterialProfile
    options:
      show_source: false

::: rend.config.StressUnit
    options:
      show_source: false

::: rend.config.DeformationRange
    options:
      show_source: false
      show_signature: true

::: rend.config.ValidationRanges
    options:
      members: [validate, values, as_rust]
      show_source: false
      show_signature: true

::: rend.config.EdgeWeighting
    options:
      show_source: false
      show_signature: true

::: rend.config.GroupWeighting
    options:
      show_source: false
      show_signature: true

## Advanced search configuration

`SearchConfig` controls evolution/optimization budgets, subsets and operator presets through `MaterialRegressor.advanced(search=...)`. `resolve_operators(profile)` yields the effective preset after additions and exclusions (exclusion takes precedence). The typed `Operator` enum and exact definitions are listed in the [operator guide](operators.md).

::: rend.config.SearchConfig
    options:
      members: [resolve_operators]
      show_source: false
      show_signature: true

::: rend.config.Operator
    options:
      filters: ["!^_", "!^MATRIX_(ADD|SUBTRACT|SCALE)$"]
      show_source: false

## Results and export

`DiscoveryResult` preserves returned models even if Python checks fail. `rejected_models` lists final Rust validator rejections.

| `DiscoveryResult` attribute | Meaning |
|---|---|
| `models` | Tuple of reported `MaterialModel` objects, sorted by full-dataset weighted MSE. |
| `report_path` | `Path \| None`: output HTML path, if generated. |
| `elapsed_seconds` | Measured wall-clock runtime. |
| `error` | `None` or a captured orchestration error. Check before using results. |
| `cancelled` | `True` on interruption. The result has no report or execution error. |
| `rejected_models` | Final Rust validation rejections with reasons (not all quick-search penalties). |

| `MaterialModel` member | Meaning |
|---|---|
| `as_string`, `as_latex` | Raw symbolic equation and formatted LaTeX when available. |
| `get_numpy_function()` | Numerical strain-energy evaluator with `X0_Mat3=F` and referenced material-direction vectors when needed, or `None` when unsupported. |
| `get_jax_function()` | Differentiable JAX evaluator when supported. |
| `mse`, `complexity` | Full-dataset weighted `clear_mse` over the Rust nominal stress targets in stress units squared, and expression complexity. [Fit metrics](mathematics.md#how-the-fit-is-scored). |
| `audit_status`, `audit_reason` | Mandatory Python float64 status and explanation. |
| `constitutive_checks` | Per-check optional independent numerical results or empty when not run. |
| `fe_kinematic_status`, `fe_robustness_status`, `fe_benchmark_status`, `fe_convergence_status` | Independent FEM outcomes (`None` if not performed). |
| `fe_convergence_metrics` | Mesh and increment comparison details when the comparison was reached. Read the corresponding `fe_*_reason` fields for messages on individual FEM checks. |
| `validity_domain` | Sampled applicability intervals and failure brackets. |
| `json_path`, `solver_path`, `calculix_umat_path` | Paths to generated JSON, Abaqus UHYPER and CalculiX ABAQUSNL exports. |

`write_material_json(model, destination, **kwargs)` takes `profile`, optional `material_directions`, `stress_unit` and `original_ranges` for [`rend.material.v4` exports](outputs.md#solver-neutral-json-export_jsontrue). `write_abaqus_uhyper(model, target, *, profile)` and `write_calculix_umat(model, destination, *, profile)` return the generated source path. To export from a saved JSON, use `rend.json_interchange.export_solver_from_json(path, directory, backend=...)` with `abaqus_uhyper`, `calculix_umat` or the default `standalone_fortran`.

::: rend.api.DiscoveryResult
    options:
      show_source: false

::: rend.model.MaterialModel
    options:
      members: [as_string, as_latex, get_numpy_function, get_jax_function]
      show_source: false

::: rend.material_export.write_material_json
    options:
      show_source: false

::: rend.solver_integration.uhyper.write_abaqus_uhyper
    options:
      show_source: false

::: rend.solver_integration.calculix.abaqusnl.write_calculix_umat
    options:
      show_source: false
