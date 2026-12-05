# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Dataset-specific Rend presets for the prepared example CSVs.

Run from the Rend repository root after installing a wheel. To run from
another directory, provide the CSV folder with --data-dir or REND_DATA_DIR.

Examples:
    python -m rend.main treloar
    python -m rend.main --all --data-dir ./examples/data

The reported checks are *sampled* numerical evidence, not material or solver
certification. The output always retains rejected/untested check information.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from rend.api import MaterialRegressor, PostSearchChecks
from rend.config import (
    DeformationRange as Range,
    FEChecks,
    SearchPhysicsChecks,
    StrongEllipticityCheck,
    MaterialProfile as Profile,
    SearchConfig,
    StressUnit,
    ValidationRanges,
    GroupWeighting,
)
from rend.constitutive import ConstitutiveChecks


_DATASETS = {
    "treloar": "treloar.csv",
    "fiber_composit": "fiber_composit.csv",
    "reinforced_membran": "reinforced_membran.csv",
    "soft_elastometer": "elastomer.csv",
    "asics_foam": "foam.csv",
    "soft_beam": "bcc.csv",
}

# The elastomer preset is available for individual selection and with --all.
_DEFAULT = (
    "treloar",
    "fiber_composit",
    "reinforced_membran",
    "asics_foam",
    "soft_beam",
)
_DATA_DIR: Path | None = None
_LIVE_PLOT = False


def _csv_path(dataset: str) -> Path:
    """Find the prepared CSV for this preset."""
    data_dir = _DATA_DIR or Path(os.environ.get("REND_DATA_DIR") or "examples/data")
    path = data_dir.expanduser() / _DATASETS[dataset]
    if path.is_file():
        return path.resolve()
    raise FileNotFoundError(
        f"{dataset}: prepared CSV not found at {path.resolve()}. "
        "Use --data-dir or REND_DATA_DIR to point to the Rend examples/data directory."
    )


def _checks(
    *,
    stress: bool = False,
    tangent: bool = False,
    objectivity: bool = False,
    stress_covariance: bool = False,
    material_symmetry: bool = False,
    reference: bool = False,
    domain: bool = True,
    max_states: int = 24,
) -> ConstitutiveChecks:
    """Select only implemented constitutive checks; no unit or cross-engine parity audit."""
    return ConstitutiveChecks(
        stress=stress,
        tangent=tangent,
        objectivity=objectivity,
        stress_covariance=stress_covariance,
        material_symmetry=material_symmetry,
        reference=reference,
        domain=domain,
        relative_tolerance=0.02,
        absolute_tolerance=1e-5,
        step=2e-4,
        max_states=max_states,
    )


def _run(
    dataset: str,
    *,
    name: str,
    profile: Profile,
    ranges: ValidationRanges,
    stress_unit: StressUnit,
    target_mse: float,
    constitutive_checks: ConstitutiveChecks,
    strong_ellipticity: bool,
    reference_stability: bool,
    fe: bool | FEChecks = False,
    fibers: tuple[tuple[float, float, float], ...] = (),
):
    """Create one explicit typed run; do not turn absent validations into passes."""
    ranges.validate(profile)
    equalized_weights = GroupWeighting(balance_tags=True)
    regressor = MaterialRegressor.advanced(
        search=SearchConfig(parsimony_penalty=5e-7, num_islands=16, island_size=1000),
        name=name,
        csv_path=_csv_path(dataset),
        profile=profile,
        max_generations=500,
        target_mse=target_mse,
        validation_ranges=ranges,
        search_checks=SearchPhysicsChecks(
            strong_ellipticity=StrongEllipticityCheck(step=0.04) if strong_ellipticity else None,
            reference_stability=reference_stability,
        ),
        stress_unit=stress_unit,
        post_search_checks=PostSearchChecks(
            constitutive=constitutive_checks,
            fe=FEChecks() if fe is True else (fe if fe is not False else None),
        ),
        material_directions=fibers,
        verbose=True,
        live_plot=_LIVE_PLOT,
        export_json=True,
        export_uhyper=True,
        export_calculix_umat=True,
        group_weighting=equalized_weights,
    )
    result = regressor.run()
    if result.error:
        raise RuntimeError(f"{dataset}: {result.error}")
    if not result.cancelled:
        print(f"[{dataset}] Pareto: {len(result.models)} | report: {result.report_path}")
    return result


def treloar():
    """Maximum *implemented* verification of isotropic Treloar rubber.

    The planar branch stores axial stretch and nominal P11.
    """
    return _run(
        "treloar",
        name="Treloar — full validation",
        profile=Profile.INCOMPRESSIBLE_ISOTROPIC,
        ranges=ValidationRanges(
            uniaxial=Range(1.0, 7.7),
            biaxial=Range(1.0, 4.5),
            planar=Range(1.0, 7.7),
            shear=Range(0.0, 4.8),
            volumetric=None,
        ),
        stress_unit=StressUnit.MPA,
        target_mse=1e-3,
        strong_ellipticity=True,
        reference_stability=True,
        constitutive_checks=_checks(
            stress=True,
            tangent=True,
            objectivity=True,
            stress_covariance=True,
            material_symmetry=True,
            reference=True,
            domain=True,
            max_states=80,  # includes shear samples; the usual 18-stop cap does not
        ),
        fe=FEChecks(
            kinematic=True,
            robustness=True,
            benchmark=True,
            convergence=True,
        ),
    )


def fiber_composit():
    """Synthetic fiber composite with biaxial and six directional shear curves."""
    return _run(
        "fiber_composit",
        name="Synthetic fiber composite — dispersive anisotropy",
        profile=Profile.INCOMPRESSIBLE_ANISOTROPIC_DISPERSIVE,
        ranges=ValidationRanges(
            uniaxial=None,
            biaxial=Range(1.0, 1.10),
            planar=None,
            shear=Range(0.0, 0.50),
            volumetric=None,
        ),
        stress_unit=StressUnit.KPA,
        target_mse=1e-3,
        strong_ellipticity=True,
        reference_stability=True,
        # The synthetic data use the three coordinate axes as material directions.
        fibers=((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
        constitutive_checks=_checks(
            stress=True,
            tangent=True,
            objectivity=True,
            stress_covariance=True,
            material_symmetry=True,  # warranted axis-preserving rotations only
            reference=True,
            domain=True,
            max_states=40,
        ),
        fe=FEChecks(kinematic=True, robustness=True),
    )


def reinforced_membran():
    """Synthetic reinforced membrane with biaxial curves."""
    return _run(
        "reinforced_membran",
        name="Synthetic reinforced membrane — anisotropy",
        profile=Profile.INCOMPRESSIBLE_ANISOTROPIC,
        ranges=ValidationRanges(
            uniaxial=None,
            biaxial=Range(1.0, 1.23),
            planar=None,
            shear=None,
            volumetric=None,
        ),
        stress_unit=StressUnit.MPA,
        target_mse=1e-3,
        strong_ellipticity=True,
        reference_stability=True,
        fibers=((0.0, 1.0, 0.0),),
        constitutive_checks=_checks(
            stress=True,
            tangent=True,
            objectivity=True,
            stress_covariance=True,
            material_symmetry=True,
            reference=True,
            domain=True,
            max_states=20,
        ),
        fe=FEChecks(kinematic=True, robustness=True),
    )


def soft_elastometer():
    """Zenodo soft-fracture elastomer: fit one quasi-static tensile path only.

    Data up to rupture are not evidence of global ellipticity or a recoverable
    hyperelastic response, hence reference/rank-one/FE filters are not imposed.
    """
    return _run(
        "soft_elastometer",
        name="Soft elastomer — tensile experiment",
        profile=Profile.INCOMPRESSIBLE_ISOTROPIC,
        ranges=ValidationRanges(
            uniaxial=Range(1.0, 2.34),
            biaxial=None,
            planar=None,
            shear=None,
            volumetric=None,
        ),
        stress_unit=StressUnit.KPA,
        target_mse=1e-4,
        strong_ellipticity=False,
        reference_stability=False,
        constitutive_checks=_checks(
            stress=True,
            objectivity=True,
            stress_covariance=True,
            material_symmetry=True,
            reference=True,
            domain=True,
            tangent=True,
            max_states=12,
        ),
        fe=FEChecks(
            kinematic=True,
            robustness=True,
            benchmark=True,
            convergence=True,
        ),
    )


def asics_foam():
    """CANN footwear foam: tensile and compression curves, no shear/volume."""
    return _run(
        "asics_foam",
        name="ASICS foam — tension and compression",
        profile=Profile.COMPRESSIBLE_ISOTROPIC,
        ranges=ValidationRanges(
            uniaxial=Range(0.40, 1.30),
            biaxial=None,
            planar=None,
            shear=None,
            volumetric=None,
        ),
        stress_unit=StressUnit.MPA,
        target_mse=1e-2,
        strong_ellipticity=False,
        reference_stability=False,
        constitutive_checks=_checks(
            stress=True,
            objectivity=True,
            material_symmetry=True,
            reference=False,
            domain=True,
            max_states=12,
        ),
    )


def soft_beam():
    """CPShub BCC cubic effective model: training includes volumetric rows.

    The source simulation stresses were in Pa; this *_FP.csv uses scaled
    values (~raw Pa / 1000), labelled kPa. No additional conversion is made.
    Macroscopic lattice instabilities need not satisfy local ellipticity, so
    that filtering and the FE postcheck are deliberately off.
    """
    return _run(
        "soft_beam",
        name="BCC beam lattice — effective cubic",
        profile=Profile.COMPRESSIBLE_CUBIC,
        ranges=ValidationRanges(
            uniaxial=Range(0.74, 1.50),
            biaxial=Range(0.63, 1.30),
            planar=Range(0.935, 1.50),
            shear=Range(0.0, 0.50),
            # Extreme hydrostatic data stay in the fit, but not in separate
            # unconditional stability probes of this effective lattice.
            volumetric=None,
        ),
        stress_unit=StressUnit.KPA,
        target_mse=1e-3,
        strong_ellipticity=False,
        reference_stability=False,
        fibers=((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
        constitutive_checks=_checks(
            stress=True,
            objectivity=True,
            material_symmetry=True,  # the 24 proper cubic rotations
            reference=False,
            domain=True,
            max_states=50,
        ),
    )


# Lambdas intentionally resolve the functions at call time (easy test/mocking).
RUNS = {
    "treloar": lambda: treloar(),
    "fiber_composit": lambda: fiber_composit(),
    "reinforced_membran": lambda: reinforced_membran(),
    "asics_foam": lambda: asics_foam(),
    "soft_elastometer": lambda: soft_elastometer(),
    "soft_beam": lambda: soft_beam(),
}


def main(selection: str | None = None):
    """Run the default presets, one named preset, or all presets."""
    if selection is None:
        names = _DEFAULT
    elif selection == "all":
        names = tuple(RUNS)
    elif selection in RUNS:
        names = (selection,)
    else:
        raise ValueError(f"Ismeretlen dataset: {selection!r}. Választható: {', '.join(RUNS)}")

    results = {}
    failures = {}
    for dataset in names:
        print(f"\n{'=' * 72}\n{dataset}\n{'=' * 72}", flush=True)
        try:
            result = RUNS[dataset]()
            results[dataset] = result
            if result.cancelled:
                return results
        except Exception as exc:
            # Keep the independent experiments running if one dataset fails.
            failures[dataset] = str(exc)
            print(f"[{dataset}] HIBA: {type(exc).__name__}: {exc}", flush=True)
    if failures:
        summary = "; ".join(f"{key}: {msg}" for key, msg in failures.items())
        raise RuntimeError(f"{len(failures)} sikertelen futás: {summary}")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Rend dataset-specific validation presets")
    parser.add_argument(
        "dataset", nargs="?", choices=tuple(RUNS), help="One dataset (defaults to the standard set)"
    )
    parser.add_argument("--all", action="store_true", help="Run all available datasets")
    parser.add_argument("--data-dir", type=Path, help="Folder containing the supplied CSV files")
    parser.add_argument("--live-plot", action="store_true", help="Show live plots")
    args = parser.parse_args()
    if args.all and args.dataset:
        parser.error("Choose either a dataset or --all, not both")
    _DATA_DIR = args.data_dir
    _LIVE_PLOT = args.live_plot
    results = main("all" if args.all else args.dataset)
    if any(result.cancelled for result in results.values()):
        raise SystemExit(130)
