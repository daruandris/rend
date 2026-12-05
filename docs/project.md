# Project

## About the project

I am a Computer Science MSc student with a particular interest in symbolic regression. Rend originated from a question: what if a symbolic regression engine could operate on mathematical objects rather than just scalar quantities? This idea led me to develop `rsr`, a symbolic regression engine that currently supports scalar, vector, and matrix expressions.

While looking for practical applications of the engine, I came across hyperelastic material modeling. Its mathematical formulation, based on tensor operations and invariant-based strain-energy functions, was a natural fit for the capabilities of `rsr`. I developed a Python wrapper around the Rust engine, extending it with material-specific configurations, physical and numerical verification, and finite element solver integration. This is how Rend came to be.

In the long term, I would like to explore symbolic regression over other mathematical objects, such as quantum states and operators for quantum circuit synthesis, functions and differential operators for differential equation discovery, and graphs for discovering graph transformations and graph-based functions. These are long-term research interests, as they would require substantial architectural changes beyond the current design of `rsr`.

## Development roadmap

Rend currently focuses on the discovery and calibration of hyperelastic constitutive models. Future development aims to extend its capabilities beyond purely hyperelastic material behavior.

Potential development directions include:

- Viscoelasticity
- Damage and stress softening
- Solver integration for anisotropic material models
- Linux support

Development priorities depend on user requirements. These directions do not constitute a commitment to specific features or release dates.

## Feedback and collaboration

Feedback from researchers, engineers, and software developers is welcome, particularly regarding:

- Constitutive model discovery and calibration
- Experimental datasets and benchmarks
- Physical and numerical verification
- Integration into existing engineering workflows
- Additional material profiles and solver adapters

Submit bug reports and feature requests through [GitHub Issues](https://github.com/daruandris/rend/issues).

## Contact

**Maintainer:** Daru András

**Email:** [daruandris@gmail.com](mailto:daruandris@gmail.com)

**GitHub:** [rend](https://github.com/daruandris/rend)
