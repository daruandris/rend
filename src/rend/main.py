# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Run the Quick Start fit using my_data.csv in the working directory."""

from rend import (
    MaterialRegressor,
    MaterialProfile,
    ValidationRanges,
    DeformationRange,
    StressUnit,
)


if __name__ == "__main__":
    regressor = MaterialRegressor(
        csv_path="my_data.csv",
        profile=MaterialProfile.INCOMPRESSIBLE_ISOTROPIC,
        stress_unit=StressUnit.MPA,  # must match the numbers in the CSV
        max_generations=1000,
        target_mse=1e-3,
        validation_ranges=ValidationRanges(
            uniaxial=DeformationRange(1.0, 1.2),
            biaxial=None,
            planar=None,
            shear=None,
        ),
    )
    result = regressor.run()
    if result.cancelled:
        raise SystemExit(130)
    if result.error:
        raise RuntimeError(result.error)
    print(result.report_path)
    for model in result.models[:3]:
        print(model.mse, model.as_string)
