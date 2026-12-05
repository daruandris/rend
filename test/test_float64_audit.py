"""Independent Python float64 screening; no Rust or external FEM solver."""

import numpy as np
import pytest

from rend.f64_audit import Float64Auditor, _states


class Model:
    def __init__(self, fn):
        self.fn = fn

    def get_numpy_function(self):
        return self.fn


def config(**changes):
    defaults = dict(
        check_strong_ellipticity=True,
        check_reference_stability=True,
        validation_lambda_min=0.9,
        validation_lambda_max=1.1,
        validation_gamma_max=0.1,
    )
    defaults.update(changes)
    return defaults


def test_identity_always_probed_even_when_all_modes_disabled():
    cfg = config(disabled_validation_modes=["uniaxial", "biaxial", "planar", "shear", "volumetric"])
    states = list(_states(cfg, compressible=False))
    assert len(states) == 1
    assert states[0][0] == "identity"
    assert np.allclose(states[0][1], np.eye(3))


def test_each_configured_mode_is_probed_when_enabled():
    types = {mode for mode, _ in _states(config(), False)}
    assert types == {"identity", "uniaxial", "biaxial", "planar", "shear"}
    types = {mode for mode, _ in _states(config(), True)}
    assert "volumetric" in types


def test_incompressible_volumetric_range_is_rejected():
    with pytest.raises(ValueError, match="Volumetric"):
        list(_states(config(validation_ranges={"volumetric": {"min": 0.9, "max": 1.1}}), False))


def test_unparseable_equation_is_rejected_without_crash():
    ok, reason = Float64Auditor(config(), False, []).check(Model(None), 1.0)
    assert ok is False
    assert "cannot be evaluated" in reason


def test_nonfinite_evaluation_is_rejected_not_crashed():
    ok, reason = Float64Auditor(config(), False, []).check(Model(lambda **_: np.nan), 1.0)
    assert ok is False
    assert "non-finite" in reason


def test_reference_stress_is_checked_separately_from_f64():
    def energy(X0_Mat3, **_):
        return 10 * X0_Mat3[0, 0]

    ok, reason = Float64Auditor(config(), True, []).check(Model(energy), 1.0)
    assert ok is True, reason


def test_zero_energy_is_neutral_and_passes_sampled_checks():
    def zero(X0_Mat3, **_):
        return 0.0

    ok, reason = Float64Auditor(config(), False, []).check(Model(zero), 1.0)
    assert ok is True, reason


def test_negative_curvature_is_checked_separately_from_f64():
    # Stationary at I but strictly negative along rank-one directions.
    def energy(X0_Mat3, **_):
        return -np.sum((X0_Mat3 - np.eye(3)) ** 2)

    ok, reason = Float64Auditor(config(), True, []).check(Model(energy), 1.0)
    assert ok is True, reason
    from rend.validity_domain import _sample_check

    state = np.eye(3)
    physical_ok, physical_reason = _sample_check(
        lambda **kw: energy(kw["X0_Mat3"]),
        state,
        {},
        compressible=True,
        kind="sampled_strong_ellipticity",
        scale=1.0,
        profile="compressible_isotropic",
    )
    assert physical_ok is False, physical_reason


def test_singular_or_invalid_function_does_not_escape():
    def bad(**kwargs):
        raise ZeroDivisionError("singularity")

    ok, reason = Float64Auditor(config(), False, []).check(Model(bad), 1.0)
    assert ok is False
    assert "ZeroDivisionError" in reason


def test_rank_one_projection_satisfies_volume_constraint():
    from rend.f64_audit import _rank_one

    F = np.eye(3)
    H = _rank_one(F, [1.0, 1.0, 1.0], [1.0, 0.0, 0.0], False)
    assert H is not None
    assert np.trace(H) == pytest.approx(0.0, abs=1e-12)
