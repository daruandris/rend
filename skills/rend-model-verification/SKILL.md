---
name: rend-model-verification
description: Compare Rend hyperelastic candidates and verify their suitability for a specified application using fit data, sampled checks, material JSON, and target-solver evidence.
---

# Verify Rend material models for an application

Start with the intended decision and identify the exact model and run before comparing results across reports or solver files. Use the matching inputs, `result.html` or `DiscoveryResult`, and material JSON as available. With a saved JSON alone, interpret its recorded checks and run independent comparisons where inputs are available. Mark any fit or check details absent from the available evidence. Consult the [report and JSON guide](https://daruandris.github.io/rend/outputs/), [validation stages](https://daruandris.github.io/rend/validation/), and [validation for engineering decisions](https://daruandris.github.io/rend/validation-for-engineering-decisions/).

## Set the acceptance criteria

- Establish the required profile, units, axes, measured and operating deformation paths and ranges, and the intended geometry, boundary conditions and solver setup. Get application-specific tolerances for stress, reactions, displacement or other relevant outputs. Record which checks must pass and which are informative. When acceptance criteria are missing, report comparative evidence and ask for the criteria needed for a suitability verdict.
- Confirm that measurement conventions, retained branches and CSV identity match the run. Review the prepared CSV's audit or inspect the relevant source data. Identify independent measurements or held-out branches. Note when the fit and the reported errors use the same observations or when the intended path was unmeasured. See the [data preparation skill](https://github.com/daruandris/rend/tree/main/skills/rend-data-preparation) for what the audit should contain.

## Compare candidates and their evidence

1. Inspect measured and predicted curves, residuals and meaningful errors per loading mode, tag and stress component over the operating interval. Inspect reference, endpoints and steep or low-amplitude regions where they matter. Global and per-tag R² are unweighted. Use an error in measured units when a nearly flat branch makes R² uninformative. `clear_mse` is the weighted full-data fit error in stress units squared, and `target_mse` is the variance-scaled search stop criterion. Prefer the simplest eligible candidate when fit and verification evidence are comparable.
2. Review final Rust admission and the mandatory float64 audit, then each required constitutive and FEM check. Report pass, fail, skipped or unverified with the stated reason. A candidate in `DiscoveryResult.models` has passed final Rust admission and can still fail a post-search check. When a JSON field is absent, use the report or result object to determine what was assessed. In `validation.extended`, `false` indicates the configured interval lacks common passing coverage. Consult the report for the individual intervals and failure brackets.
3. Compare the sampled passing bounds with each complete application interval in the same coordinates and directions. Compare principal stretches with stretches, signed shear with signed shear, and volumetric bounds using a common convention for `J` and principal stretch. Report measured coverage separately from sampled physics coverage. One-dimensional paths leave mixed or off-axis states outside the sampled evidence unless specifically exercised.

## Verify the target solver when required

1. Confirm that the adapter supports the candidate's profile and expression. Link the artifact to the exact candidate JSON and record its hash or equivalent identity. Use the [solver integration guide](https://daruandris.github.io/rend/solver-integration/) for supported backends, build requirements and reference comparisons.
2. Compare material-point energy, stress and any derivative or tangent the interface supplies with independent values in the solver's stress measure, frame and component convention. Choose deformations that exercise the important modes and stay inside their usable domain. Record states, errors and tolerances.
3. Compile and load the routine in the target solver. Check a prescribed one-element case against expected stresses and reactions, then a free-DOF case that exercises equilibrium and the tangent when required for the application. Check the representative geometry and load path against independent measurements, and run mesh or load-increment comparisons as needed. Record the solver version, settings, outputs and failure reasons. If the solver is unavailable, leave its checks unverified and identify the remaining verification step.

Return the candidate identifier and equation or JSON, per-path fit and coverage, check outcomes, and the applicability limits. State which candidates meet the agreed criteria, which fail, and which are still unverified. If none meets them, identify the decisive gap and any candidates still suitable for a more limited, explicitly defined use.
