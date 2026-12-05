"""Regression of the former FE validation *problem definitions*, without GPL imports.

These are independent checks of numerical target and physical BC, not a claim
of running the historical FElupe solver in this environment.
"""

import numpy as np
import pytest
import os
import subprocess
import sys
from pathlib import Path

from rend.fe_backend import _dirichlet, cube, FEMMaterial, solve
from rend.model import MaterialModel
from rend.validation import Validator


def test_i1_i2_operators_match_independent_invariant_and_gradient_formula():
    """The solver fix must not conceal a symbolic/JAX invariant mismatch."""
    import jax
    import jax.numpy as jnp

    model = MaterialModel("W = 0.4*(I1_bar(X0_Mat3)-3) + 0.1*(I2_bar(X0_Mat3)-3)", 4, 0.01)
    fun = model.get_jax_function()
    F = np.array([[1.08, 0.07, 0.0], [0.0, 0.96, 0.03], [0.0, 0.0, 1.02]])
    C = F.T @ F
    J = np.linalg.det(F)
    I1 = np.trace(C)
    I2 = 0.5 * (I1**2 - np.trace(C @ C))
    expected = 0.4 * (I1 / J ** (2 / 3) - 3) + 0.1 * (I2 / J ** (4 / 3) - 3)
    np.testing.assert_allclose(float(fun(X0_Mat3=jnp.asarray(F))), expected, rtol=1e-12, atol=1e-12)
    grad = np.asarray(jax.grad(lambda x: fun(X0_Mat3=x))(jnp.asarray(F)))
    numerical = np.zeros((3, 3))
    h = 1e-6
    for i in range(3):
        for j in range(3):
            plus = F.copy()
            plus[i, j] += h
            minus = F.copy()
            minus[i, j] -= h
            numerical[i, j] = (
                float(fun(X0_Mat3=jnp.asarray(plus))) - float(fun(X0_Mat3=jnp.asarray(minus)))
            ) / (2 * h)
    np.testing.assert_allclose(grad, numerical, rtol=1e-6, atol=1e-7)


def assigned(points, mode, move, clamp):
    idx, vals = _dirichlet(points, mode, move, clamp=clamp)
    return dict(zip(idx.tolist(), vals.tolist()))


def test_uniaxial_symmetry_planes_and_driven_face_clamp_reproduce_old_problem():
    p, _ = cube(4)
    a = assigned(p, "uniaxial", 0.3, True)
    for node, x in enumerate(p):
        if np.isclose(x[0], 0):
            assert a[3 * node] == 0
        if np.isclose(x[1], 0):
            assert a[3 * node + 1] == 0
        if np.isclose(x[2], 0):
            assert a[3 * node + 2] == 0
        if np.isclose(x[0], 1):
            assert [a[3 * node + i] for i in range(3)] == [0.3, 0.0, 0.0]
    # The left x=0 face must NOT be fully gripped (the original port did this).
    left_free_lateral = next(
        i for i, x in enumerate(p) if np.isclose(x[0], 0) and x[1] > 0 and x[2] > 0
    )
    assert 3 * left_free_lateral + 1 not in a
    assert 3 * left_free_lateral + 2 not in a


def test_uniaxial_without_clamp_leaves_driven_face_transverse_dofs_free():
    p, _ = cube(4)
    a = assigned(p, "uniaxial", -0.2, False)
    i = next(i for i, x in enumerate(p) if np.isclose(x[0], 1) and x[1] > 0 and x[2] > 0)
    assert a[3 * i] == -0.2
    assert 3 * i + 1 not in a and 3 * i + 2 not in a


def test_biaxial_symmetry_and_shear_grips():
    p, _ = cube(3)
    a = assigned(p, "biaxial", 0.12, False)
    for node, x in enumerate(p):
        for axis in range(3):
            if np.isclose(x[axis], 0):
                assert a[3 * node + axis] == 0
        if np.isclose(x[0], 1):
            assert a[3 * node] == 0.12
        if np.isclose(x[1], 1):
            assert a[3 * node + 1] == 0.12
    a = assigned(p, "shear", 0.12, False)
    for node, x in enumerate(p):
        if np.isclose(x[1], 0):
            assert [a[3 * node + i] for i in range(3)] == [0.0, 0.0, 0.0]
        if np.isclose(x[1], 1):
            assert [a[3 * node + i] for i in range(3)] == [0.12, 0.0, 0.0]


def test_validation_load_cases_and_meshes_match_original_felupe(monkeypatch):
    v = Validator(
        is_compressible=False,
        profile="incompressible_isotropic",
        validation_ranges={
            "uniaxial": {"min": 1.0, "max": 7.7},
            "biaxial": {"min": 1.0, "max": 4.5},
            "shear": {"min": 0.0, "max": 4.8},
        },
    )
    calls = []

    def fake_run(mat, mode, end_move, n=2, steps_count=5, clamp=False):
        calls.append((mode, end_move, n, steps_count, clamp))
        return True, ""

    monkeypatch.setattr(v, "_run", fake_run)
    assert v._step1_kinematic_cross_validation(object())[0] is True
    assert set(calls) == {
        ("uniaxial", 0.2, 2, 5, False),
        ("biaxial", 0.2, 2, 5, False),
        ("shear", 0.2, 2, 5, False),
    }
    calls.clear()
    assert v._step2_industrial(object())[0] is True
    assert calls == [("uniaxial", 0.3, 4, 5, True), ("uniaxial", 0.3, 6, 10, True)]
    assert [case for case in v._load_cases(cap=0.12) if case[0] == "uniaxial"] == [
        ("uniaxial", 0.12)
    ]


@pytest.mark.parametrize(
    "name,expr",
    [
        ("treloar_top5", "W = (0.06290614*(I1_bar(X0_Mat3)-3))**2"),
        ("neo_hooke", "W = 0.5*(I1_bar(X0_Mat3)-3)"),
        ("mooney_rivlin", "W = 0.4*(I1_bar(X0_Mat3)-3)+0.1*(I2_bar(X0_Mat3)-3)"),
        ("treloar_top4", "W = ((0.04827492*(I1_bar(X0_Mat3)-3)+1.08702767)**2-1.181629181)"),
        (
            "treloar_top1",
            "W = (exp(1.84771681 + (I1_bar(X0_Mat3)-3)*0.09904743/4.87481594)-6.345315456)",
        ),
        ("treloar_top2", "W = exp((I1_bar(X0_Mat3)-3)/49.21699905+1.84771740)-6.345319271"),
        ("treloar_top3", "W = exp(1.84816921+0.02031258*(I1_bar(X0_Mat3)-3))-6.348186493"),
    ],
)
def test_historical_robustness_load_is_solved_not_skipped(name, expr):
    if os.environ.get("REND_SLOW_FE") != "1":
        pytest.skip("opt-in large-mesh test: set REND_SLOW_FE=1 and run one case per process")
    # Isolate JAX compilations for large/singular material Hessians. In one
    # process the accumulated XLA compilation memory can cause long stalls on
    # Windows and Linux, even when each numerical model solves correctly.
    script = f"""
import numpy as np
from rend.model import MaterialModel
from rend.fe_backend import FEMMaterial, solve
model = MaterialModel({expr!r}, 7, .01)
material = FEMMaterial(model, compressible=False, bulk=100., fibers={{}})
for n, steps in ((4, 5), (6, 10)):
    result = solve(material, 'uniaxial', .30, n=n, increments=steps, clamp=True)
    assert len(result.newton_final_residuals) == steps
    assert max(result.newton_final_residuals) < 1.49e-8
    assert np.isfinite(result.integrated_energy)
    assert np.all(np.linalg.det(result.F)>0)
    assert np.isfinite(result.reaction).all()
print('PASS')
"""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src") + (
        os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else ""
    )
    env["OPENBLAS_NUM_THREADS"] = env["OMP_NUM_THREADS"] = "1"
    completed = subprocess.run(
        [sys.executable, "-c", script],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=70,
        env=env,
        check=False,
    )
    assert completed.returncode == 0 and "PASS" in completed.stdout, (
        name,
        completed.stdout,
        completed.stderr[-2500:],
    )


def test_solver_does_not_convert_invalid_constitutive_response_into_success():
    model = MaterialModel("W = log(-J(C(X0_Mat3)))", 1, 0.0)
    mat = FEMMaterial(model, compressible=True, bulk=100.0, fibers={})
    with pytest.raises((RuntimeError, FloatingPointError, ValueError)):
        solve(mat, "uniaxial", 0.02, n=2, increments=2, clamp=True)
