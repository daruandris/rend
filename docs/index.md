# Rend: discover hyperelastic material laws


Rend is a strongly typed, physics-constrained symbolic regressor that fits strain energy to measured stresses. Unlike conventional material parameter fitting, Rend discovers both the mathematical structure and the coefficients of the constitutive law. Provide a [CSV file](csv.md) and choose a material profile. Rend searches for candidate strain-energy equations and reports their stress predictions, fit errors and validation results in HTML. Optional exports provide material subroutines for [solver integration](solver-integration.md).

The [Python API](api-reference.md) configures the search and runs the post-search checks. The Windows wheel supplies the compiled Rust `rsr` search executable. It searches tensor expressions using SIMD vectorization and optimizes their coefficients with automatic differentiation and L-BFGS. Built-in screening runs on every search, and you can request additional stability, constitutive and finite-element checks.

-   **[Install and run](usage.md)**

    Pick a precompiled Windows wheel, prepare a CSV and launch a fit.

-   **[Six runnable workflows](examples/index.md)**

    Workflows for rubber, fiber composites, reinforced membranes, elastomers, lattices and foam.

-   **[Validation explained](validation.md)**

    Follow each check from CSV preflight to the final report.

-   **[API reference](api-reference.md)**

    All public classes, constructor parameters and methods.


<section class="material-videos" aria-label="Symbolic regression videos">
  <figure class="material-videos__figure">
    <div class="material-videos__player">
      <div class="material-videos__frame">
        <video controls playsinline preload="metadata" aria-label="Treloar rubber" src="assets/videos/treloar.mp4"></video>
        <video controls playsinline preload="none" aria-label="Footwear foam" src="assets/videos/foam.mp4" hidden></video>
        <video controls playsinline preload="none" aria-label="Human myocardium" src="assets/videos/heart.mp4" hidden></video>
        <button class="material-videos__play" type="button">See animation</button>
      </div>
      <button class="material-videos__next" type="button" aria-label="Next video" title="Next video"></button>
    </div>
    <figcaption aria-live="polite">Treloar rubber</figcaption>
  </figure>
  <small>Playback is sped up. Actual runtimes are longer.</small>
</section>

## What is supported?

Rend fits hyperelastic materials. Stress follows from the derivative of the strain energy, with a pressure constraint for incompressible materials. The five [material profiles](configuration.md#material-profile-and-reference-directions) cover isotropy, fiber anisotropy with and without dispersion, and cubic symmetry. Data can include uniaxial, biaxial and planar loading, simple shear and volumetric pressure. Time-dependent effects, fatigue, damage and fracture are outside this model family.


The main result is a Pareto front of candidates ordered by their full-data weighted MSE. The HTML report also gives unweighted R² from measured stress components, applicability intervals and check outcomes. It retains candidates with failed post-search checks so you can compare their fit and validation evidence.

Rend performs material calibration rather than train–test-based machine learning. It searches for constitutive equations that reproduce the complete supplied dataset. The search balances fit quality, symbolic complexity, physical admissibility and numerical robustness.

## How to get started

1. [Install the Windows x86-64 wheel](usage.md#1-install-the-precompiled-wheel) for your CPU.
2. Run the [quick start](usage.md#3-run-your-first-fit) or try an [example workflow](examples/index.md) with its prepared CSV.
3. [Read the report](outputs.md#read-the-html-report) and review the [validation stages](validation.md).
4. [Export a candidate to a solver](solver-integration.md) when you are ready for a solver-side test.
