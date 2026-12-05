---
name: rend-solver-adapter-development
description: Design, implement, and test a new solver adapter for Rend material laws. Map the target finite-strain interface, generate its routine from material JSON, and verify compiled and solver-level behavior.
---

# Develop a new Rend solver adapter

Define the target solver and version, material subroutine interface, supported material profiles and operators, element and analysis types, and the build and execution environment. Identify the deliverables the integration needs, such as a kernel, material routine, input deck and reference results. Use the official reference for the exact target interface and the existing [Rend adapter guide](https://daruandris.github.io/rend/solver-integration/#write-another-solver-integration) for repository conventions.

## Map the constitutive interface

- Write down what the solver passes in and expects back. Include deformation or strain variables and increment convention, reference and current frames, rotation handling, stress measure, tangent definition, component order, shear scaling, and any solver-specific pressure or state variables. Resolve the unit system, reference directions and application element formulation. For incompressible profiles, identify how the solver enforces the pressure constraint.
- Load [`rend.material.v4`](https://daruandris.github.io/rend/outputs/#solver-neutral-json-export_jsontrue) with `rend.json_interchange.load_material_json`. Check that its profile, directions, stress/energy unit and expression meet the target interface. Preserve the expression tree, fitted constants and reference offsets. If decoding in a different runtime, validate the schema and allowlist node types and operators. Reject unsupported inputs with the concrete reason, including the operator name when relevant.
- Derive the target stress and consistent tangent from the same energy using the chain rule in the solver's actual variables. For an isotropic invariant interface that uses the same conventions, reuse `rend.solver_integration.invariants`, where `I1 = J**(2/3) * I1_bar`, `I2 = J**(4/3) * I2_bar` and `I3 = J**2`. For other interfaces, derive and test the required mapping. A derivative with respect to `F` or the invariant Hessian is only an intermediate result unless it is what the solver consumes.

## Implement the requested export path

Place backend code under [`rend/solver_integration`](https://github.com/daruandris/rend/tree/main/src/rend/solver_integration). Read the [UHYPER implementation](https://github.com/daruandris/rend/blob/main/src/rend/solver_integration/uhyper/__init__.py) for an invariant interface or the [CalculiX ABAQUSNL implementation](https://github.com/daruandris/rend/blob/main/src/rend/solver_integration/calculix/abaqusnl/__init__.py) for a finite-strain stress/tangent interface. Reuse shared expression lowering, differentiation and code generation when the target conventions match. Keep solver-specific transformations with the adapter.

Wire saved-material export through [`json_interchange.py`](https://github.com/daruandris/rend/blob/main/src/rend/json_interchange.py), including its CLI backend selection when applicable. Add fit-time and report integration only if the requested workflow needs it. Ensure templates and other runtime resources are available in the installed wheel and that the generated routine builds with the documented target dependencies. Document supported profiles, operator limits, commands, emitted files and what verification those files enable.

## Verify the adapter

1. Exercise valid and unsupported exports using representative material JSON. For the supported scope, choose fixtures that cover reference offsets and features that expose mapping errors, such as coupled volumetric and deviatoric response or directional terms. See the [existing solver tests and fixtures](https://github.com/daruandris/rend/blob/main/test/test_solver_integration.py).
2. Compile the generated source and compare it with an independent evaluation of the Rend law at representative physical deformations. Use the identity, applicable tension or compression, shear, volume change, and rotated or combined states as the interface warrants. Compare energy, stress and tangent or derivative arrays as applicable. When using finite differences, perturb the exact solver variables or increments and compare in the same frame and component convention as the returned tangent. The `standalone_fortran` backend can help isolate energy-kernel problems.
3. In the actual solver, compare a prescribed one-element deformation against independent stresses and reactions. Exercise a free-DOF case that requires equilibrium iterations to test the tangent and record convergence and response errors. Use the material's sampled coverage and intended operating range to choose cases. Capture generated files or hashes, compiler and solver versions, cases, tolerances and logs. A standalone compiler or material-point driver leaves solver loading and solver-level convergence unverified.

Deliver the implemented adapter and its supported interface, a reproducible build and verification procedure, and the evidence for each check that ran. State any pending target-solver checks explicitly.
