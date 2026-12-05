"""FEM Python check state machine; solver is mocked and never run."""

import numpy as np
import pytest

pytest.importorskip("jax")

from rend.model import MaterialModel
from rend.validation import Validator


def prepared_model():
    # MaterialRegressor._run initializes these status fields before calling Validator.
    model = MaterialModel("W = 0", 2, 0.1)
    for stage in ("kinematic", "robustness"):
        setattr(model, f"fe_{stage}_status", None)
        setattr(model, f"fe_{stage}_reason", "")
    return model


@pytest.fixture
def validator():
    return Validator(
        profile="incompressible_isotropic",
        is_compressible=False,
        validation_ranges={
            "uniaxial": {"min": 0.8, "max": 1.1},
            "biaxial": {"min": 1, "max": 1.2},
            "shear": {"min": -0.1, "max": 0.1},
        },
        disabled_validation_modes=["shear"],
    )


def test_disabled_modes_do_not_generate_load_cases(validator):
    assert all(mode != "shear" for mode, _ in validator._load_cases())
    assert {"uniaxial", "biaxial"} <= {mode for mode, _ in validator._load_cases()}


def test_nontrivial_loads_are_bounded_in_fe_smoke_tests(validator):
    assert all(abs(u) <= 0.2 + 1e-10 for _, u in validator._load_cases(cap=0.2))


@pytest.mark.parametrize(
    "bounds, volumes", [((0.95, 1.05), (0.95**3, 1.05**3)), ((0.8, 1.2), (0.75, 1.25))]
)
def test_volumetric_patch_uses_principal_stretch_bounds(bounds, volumes):
    validator = Validator(
        is_compressible=True,
        validation_ranges={"volumetric": {"min": bounds[0], "max": bounds[1]}},
    )
    sampled = [
        np.linalg.det(f) for mode, f in validator._benchmark_states() if mode == "volumetric"
    ]
    assert sampled == pytest.approx(volumes)


def test_solver_exception_is_converted_to_per_model_failed_status(validator, monkeypatch):
    model = prepared_model()
    monkeypatch.setattr(validator, "_create_fe_material", lambda model: object())

    def fail(*args):
        raise RuntimeError("Newton divergence")

    monkeypatch.setattr(validator, "_step1_kinematic_cross_validation", fail)
    monkeypatch.setattr(validator, "_step2_industrial", lambda material: (True, ""))
    validator.validate_pareto_front([model])
    assert model.fe_kinematic_status is False
    assert "Newton divergence" in model.fe_kinematic_reason
    assert model.fe_robustness_status is True
    assert model.passed_validation is False


def test_disabled_robustness_remains_unchecked(validator, monkeypatch):
    validator.do_robustness = False
    model = prepared_model()
    monkeypatch.setattr(validator, "_create_fe_material", lambda model: object())
    monkeypatch.setattr(validator, "_step1_kinematic_cross_validation", lambda material: (True, ""))
    validator.validate_pareto_front([model])
    assert model.fe_kinematic_status is True
    assert model.fe_robustness_status is None
    assert model.passed_validation is True


def test_model_conversion_error_fails_only_enabled_checks(validator, monkeypatch):
    validator.do_robustness = False
    model = prepared_model()
    monkeypatch.setattr(
        validator,
        "_create_fe_material",
        lambda model: (_ for _ in ()).throw(ValueError("invalid energy")),
    )
    validator.validate_pareto_front([model])
    assert model.fe_kinematic_status is False
    assert model.fe_robustness_status is None


@pytest.mark.parametrize(
    "bad",
    [
        {"uniaxial": {"min": 2, "max": 1}},
        {"uniaxial": {"min": 0, "max": 1}},
        {"unknown": {"min": 1, "max": 2}},
        {"shear": {"min": float("nan"), "max": 1}},
    ],
)
def test_validator_rejects_invalid_ranges(bad):
    with pytest.raises(ValueError):
        Validator(validation_ranges=bad)


def test_direct_validator_call_on_fresh_model_must_not_raise(validator, monkeypatch):
    validator.do_robustness = False
    model = MaterialModel("W = 0", 1, 0.1)
    monkeypatch.setattr(validator, "_create_fe_material", lambda model: object())
    monkeypatch.setattr(validator, "_step1_kinematic_cross_validation", lambda material: (True, ""))
    validator.validate_pareto_front([model])
    assert model.fe_robustness_status is None


def test_zero_fe_displacement_is_a_noop(validator):
    assert validator._run(None, "uniaxial", 0)[0] is True


def test_solver_setup_exception_is_captured_as_failed_fe_case(validator, monkeypatch):
    import rend.validation as vmod

    def raise_solver(*args, **kwargs):
        raise RuntimeError("solver cannot initialize")

    monkeypatch.setattr(vmod, "solve", raise_solver)
    passed, reason = validator._run(None, "uniaxial", 0.1)
    assert passed is False
    assert "solver cannot initialize" in reason


def test_kinematic_validation_stops_at_first_failed_loading(validator, monkeypatch):
    calls = []

    def simulate(umat, mode, displacement, **kwargs):
        calls.append(mode)
        return False, "injected failure"

    monkeypatch.setattr(validator, "_run", simulate)
    passed, reason = validator._step1_kinematic_cross_validation(object())
    assert not passed and reason == "injected failure"
    assert len(calls) == 1


def test_robustness_checks_two_meshes_and_increments(validator, monkeypatch):
    calls = []

    def simulate(umat, mode, displacement, *, n, steps_count, clamp):
        calls.append((mode, n, steps_count, clamp))
        return True, ""

    monkeypatch.setattr(validator, "_run", simulate)
    passed, reason = validator._step2_industrial(object())
    assert passed, reason
    assert [call[1:3] for call in calls] == [(4, 5), (6, 10)]


def test_robustness_reports_mesh_of_failed_case(validator, monkeypatch):
    monkeypatch.setattr(validator, "_run", lambda *args, **kwargs: (False, "mock divergence"))
    passed, reason = validator._step2_industrial(object())
    assert passed is False and "mesh=4" in reason


def test_robustness_requires_a_nontrivial_loading(validator):
    validator.disabled_modes.update({"uniaxial", "biaxial", "shear"})
    assert validator._step2_industrial(object())[0] is False
