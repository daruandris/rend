"""Test fixtures for the *Python wrapper*. No Rust executable is launched."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

# Must be set before any pyplot import; GUI window behaviour is tested manually.
os.environ["MPLBACKEND"] = "Agg"

from rend.config import DeformationRange, MaterialProfile, StressUnit, ValidationRanges


@pytest.fixture
def ranges():
    return ValidationRanges(
        uniaxial=DeformationRange(0.85, 1.3),
        biaxial=DeformationRange(0.9, 1.2),
        planar=None,
        shear=DeformationRange(-0.1, 0.2),
    )


@pytest.fixture
def valid_csv(tmp_path):
    """Three genuinely distinct uniaxial observations."""
    path = tmp_path / "measurements.csv"
    path.write_text(
        "TestType,Tag,Stretch_1,Stress_1\n"
        "uniaxial,sample,1.0,0.0\n"
        "uniaxial,sample,1.1,0.5\n"
        "uniaxial,sample,1.2,1.2\n",
        encoding="utf-8",
    )
    return path


@pytest.fixture
def rows():
    return [
        {"test_type": "uniaxial", "tag": "a", "stretches": [1.0], "stresses": [0.0]},
        {"test_type": "uniaxial", "tag": "a", "stretches": [1.1], "stresses": [1.0]},
        {"test_type": "uniaxial", "tag": "b", "stretches": [1.0], "stresses": [0.0]},
        {"test_type": "uniaxial", "tag": "b", "stretches": [1.2], "stresses": [4.0]},
        {"test_type": "shear", "tag": "fs", "stretches": [0.0], "stresses": [0.0]},
        {"test_type": "shear", "tag": "fs", "stretches": [0.2], "stresses": [0.4]},
    ]


@pytest.fixture
def api_kwargs(valid_csv, ranges, tmp_path):
    return dict(
        csv_path=valid_csv,
        profile=MaterialProfile.INCOMPRESSIBLE_ISOTROPIC,
        max_generations=20,
        target_mse=0.001,
        validation_ranges=ranges,
        search_checks=__import__("rend").SearchPhysicsChecks(
            strong_ellipticity=__import__("rend").StrongEllipticityCheck(step=0.04),
            reference_stability=True,
        ),
        stress_unit=StressUnit.MPA,
    )


@pytest.fixture
def fake_model():
    class Model:
        complexity = 4
        mse = 0.02
        latex = r"\\exp(x)"
        as_latex = r"W = \\exp(x)"
        as_string = "W = exp(x)"
        audit_status = True
        audit_reason = ""
        fe_kinematic_status = None
        fe_kinematic_reason = ""
        fe_robustness_status = False
        fe_robustness_reason = "solver did not converge"

        def get_numpy_function(self):
            return lambda **kwargs: 0.0

    return Model()
