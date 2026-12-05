# Validation for engineering decisions

Start with the intended application. Define the load paths, deformation ranges, error tolerances and solver setup that the candidate needs to support.

1. **Check the measurements.** Confirm the units, stress measures and deformation conventions for the loading families you actually measured. Include any relevant specimen axes and reference directions. See [CSV guide](csv.md).
2. **Set the fit and screening scope.** Choose the material profile and configure the deformation intervals that matter to the application. Enable search-time stability checks when those criteria should influence which equations are returned. See [Configuration](configuration.md) and [Search-time checks](validation.md#2-optional-search-time-rust-physics-checks).
3. **Compare the returned candidates.** Review the curves and errors on your operating paths. Use the applicable constitutive and FEM checks, then compare the sampled passing intervals with the intended ranges. An affine patch checks stress and reactions at prescribed deformations. A free-DOF study also exercises equilibrium and mesh or increment sensitivity. See [Validation](validation.md) and [Read the HTML report](outputs.md#read-the-html-report).
4. **Verify the solver implementation.** Start by comparing the generated routine with independent material-point results. Then run one-element and representative free-DOF cases in the target solver. See [Solver integration and benchmark results](solver-integration.md).
5. **Check the application.** Compare against independent measurements, and check the actual geometry, boundary conditions, mesh, increments and solver version. Record the deformation ranges and loading paths covered by the evidence.

Rend's screening results support candidate selection. Base industrial qualification on verification in the intended application and target solver.

The [Treloar workflow](examples/treloar.md) illustrates the full sequence through a generated solver deck. The [soft elastomer workflow](examples/soft_elastometer.md) illustrates an exploratory single-curve fit.

To select and verify a material model for your specific application, you can use the [model verification skill](https://github.com/daruandris/rend/tree/main/skills/rend-model-verification) with an AI coding agent or an LLM.

