---
name: rend-workflow-integration
description: Design or build an application-specific Rend UI, batch pipeline, or service. Elicit the application requirements, resolve every fit parameter, minimize per-run input, and connect an existing solver export when needed.
---

# Integrate Rend into an application

Define the user-facing workflow and its effective configuration together. Ask the application owner about the intended use before choosing defaults. Use approved project specifications and representative data to resolve what is already known, then ask for the remaining decisions in domain terms. For example, ask which load paths and deformation limits a part must see in service before assigning `ValidationRanges`.

## Establish the application requirements

- Identify the users, the material or part they work on, and the decision they need to make. Establish whether the output is a fit for comparison, a law to verify in a solver, or an input to a particular production workflow. Identify the UI, batch, or service entry point and the downstream consumer.
- Ask for representative input and its source conventions. Establish whether it is a Rend CSV or raw data, what each channel measures, the stress and strain measures, units, signs, reference dimensions and frame, and the loading modes and branch tags. Confirm material symmetry, compressibility and any reference directions from the application and source evidence. For raw data, use the [data preparation skill](https://github.com/daruandris/rend/tree/main/skills/rend-data-preparation) to define and audit each supported conversion.
- Ask for actual operating paths, directions, stretch, shear or volume bounds, and the fit errors and verification outcomes that matter on each path. Record which measurements cover these paths and which checks need independent data. Separate physical acceptance thresholds from search budget and runtime constraints.
- Ask which solver, version, material interface, elements, and execution environment are in scope. Establish whether the workflow needs a report, material JSON, solver source, a verification run, or a combination. Define who selects a candidate and the required evidence for automatic selection, including what happens if none qualifies.

## Resolve every parameter

Use the [configuration guide](https://daruandris.github.io/rend/configuration/) and [public API](https://daruandris.github.io/rend/api-reference/) for the installed Rend version. Make a configuration table for the application owner. For each applicable parameter and nested field, record its API name, meaning, unit or coordinate convention, accepted values, and the exact fixed value, derivation rule, or per-run input. Include the reason for the choice and the effect of disabling an option. Explain existing defaults when proposing them and confirm the resolved configuration with the owner before relying on it. If a necessary value or its physical meaning remains unresolved, ask about it and mark the affected preset incomplete.

| Parameter group | Decisions to resolve |
|---|---|
| Data and material | `csv_path`, `profile`, `stress_unit`, `material_directions`, input format and verified conversions. `stress_unit` labels the CSV numbers. Convert values explicitly when changing units. |
| Screening intervals | Resolve `uniaxial`, `biaxial`, `planar`, `shear`, and `volumetric` separately, including any `None`. Use stretch for the first three, signed engineering shear for shear, and principal stretch for the volumetric API interval. Convert a supplied equitriaxial volume ratio via `lambda = J**(1/3)`. Skipping probes for a path leaves its observed rows in the fit. |
| Search budget and objective | Resolve `max_generations`, `target_mse`, and the effective `SearchConfig` fields, including defaults retained by the ordinary constructor. `target_mse` is a variance-scaled, weighted early-stop threshold. Specify application errors separately in the relevant units and paths. |
| Weighting | Resolve `edge_weighting` and `group_weighting`, including which ends, modes or tags get extra influence, or explicitly use unity weights. Confirm the effect of weights on the fit objective. |
| Physics and FEM | Resolve `search_checks`, `post_search_checks` and their enabled checks, numerical steps, tolerances and sampling limits. Explain the phase and scope of each. The mandatory float64 audit and sampled applicability scan still run when optional checks are disabled. |
| Run and outputs | Resolve `name`, `verbose`, `live_plot`, `export_json`, `export_uhyper` and `export_calculix_umat`. Specify where artifacts go and which external solver checks, if any, are required before handoff. |

Once the owner approves the configuration, put stable choices in a versioned preset and derive values only from verified metadata or agreed rules. Document how values are resolved when metadata and a fixed preset disagree. Ask end users only for required values that vary per run. A fixed-profile application can take a CSV as its sole input when its units, conventions and operating requirements are already established. Provide access to the effective settings for review and troubleshooting.

## Build and verify the workflow

1. When the workflow fits data, use one fitting path through `MaterialRegressor(...).run()` for the UI and unattended execution. Use `MaterialRegressor.advanced(search=...)` when the preset calls for search overrides. Validate inputs and resolve the preset before launching a long fit. Keep fitting in a worker for a responsive UI, disable native live plotting for unattended runs, and report only progress and cancellation that the integration can observe or implement.
2. Keep per-run artifacts together and record input identity, preset version, effective settings, Rend version and any solver/toolchain version used. Handle `DiscoveryResult.error`, a search with no suitable models, an unsupported export, and a solver that was skipped or failed. Report fitting, file generation and solver verification as separate outcomes.
3. Use the [solver support table](https://daruandris.github.io/rend/solver-integration/) to restrict exports to the target. For a `compressible_isotropic` CalculiX application, use the CalculiX ABAQUSNL backend for 3D solids with a `J`-dependent energy. Enable its fit-time export or use `export_solver_from_json(..., backend="calculix_umat")` on the selected material JSON. If the owner needs another solver interface, use the [adapter development skill](https://github.com/daruandris/rend/tree/main/skills/rend-solver-adapter-development).
4. Apply the agreed candidate criteria using the [model verification skill](https://github.com/daruandris/rend/tree/main/skills/rend-model-verification). Test the normal input path with a representative dataset, verify UI and batch resolve the same settings for the same input, and exercise an invalid input or ineligible export. Check that the artifacts and their verification status reach the intended consumer.
