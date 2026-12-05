"""Verify an installed Windows wheel by running a short search."""

import os
from contextlib import chdir
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory


def main():
    os.environ.setdefault("MPLBACKEND", "Agg")
    from rend import (
        DeformationRange,
        MaterialProfile,
        MaterialRegressor,
        SearchConfig,
        StressUnit,
        ValidationRanges,
    )

    package = files("rend")
    for resource in (
        "_bin/rsr.exe",
        "templates/report.html",
        "solver_integration/calculix/abaqusnl/umat.f90.in",
    ):
        if not package.joinpath(*resource.split("/")).is_file():
            raise SystemExit(f"Rend package is missing {resource}")

    with TemporaryDirectory(prefix="rend-smoke-") as directory, chdir(directory):
        csv = Path("uniaxial.csv")
        csv.write_text(
            "TestType,Tag,Stretch_1,Stress_1\n"
            "uniaxial,smoke,1.00,0.00\n"
            "uniaxial,smoke,1.10,0.18\n"
            "uniaxial,smoke,1.20,0.39\n",
            encoding="utf-8",
        )
        result = MaterialRegressor.advanced(
            search=SearchConfig(
                num_islands=1, island_size=8, subset_size=None, mini_batch_size=16, opt_prob=0.0
            ),
            csv_path=csv,
            profile=MaterialProfile.INCOMPRESSIBLE_ISOTROPIC,
            stress_unit=StressUnit.MPA,
            max_generations=1,
            target_mse=1e-3,
            validation_ranges=ValidationRanges(
                uniaxial=DeformationRange(1.0, 1.2), biaxial=None, planar=None, shear=None
            ),
            live_plot=False,
            verbose=False,
        ).run()
        if result.error or result.cancelled:
            raise SystemExit(f"Wheel search failed: {result.error or 'cancelled'}")
        if result.report_path is None or not Path(result.report_path).is_file():
            raise SystemExit("Wheel search did not produce an HTML report")
    print("Rend ran the bundled RSR search and wrote an HTML report.")


if __name__ == "__main__":
    main()
