"""Live GPL-free reference-FEM and JAX differential regression tests."""

import numpy as np
import pytest
import jax
import jax.numpy as jnp
from rend.model import MaterialModel
from rend.fe_backend import FEMMaterial, cube, patch, solve
from rend.validation import Validator

COMPRESSIBLE = "W = 0.5*(I1(C(X0_Mat3))-3) - log(J(C(X0_Mat3))) + 20*(J(C(X0_Mat3))-1)**2"
ISOCHORIC = "W = 0.5*(I1_bar(X0_Mat3)-3)"


def test_jax_ad_exact_pk1_and_tangent():
    model = MaterialModel(COMPRESSIBLE, 1, 0.1)
    fn = model.get_jax_function()
    F = jnp.diag(jnp.array([1.05, 0.98, 1.02]))
    stress = jax.grad(lambda f: fn(X0_Mat3=f))(F)
    tangent = jax.hessian(lambda f: fn(X0_Mat3=f))(F)
    assert stress.shape == (3, 3)
    assert tangent.shape == (3, 3, 3, 3)
    np.testing.assert_allclose(tangent, np.transpose(tangent, (2, 3, 0, 1)), atol=1e-9)
    assert np.isfinite(tangent).all()


@pytest.mark.parametrize("compressible,expression", [(True, COMPRESSIBLE), (False, ISOCHORIC)])
def test_patch_two_meshes_and_nonlinear_solver(compressible, expression):
    model = MaterialModel(expression, 2, 0.1)
    m = FEMMaterial(model, compressible=compressible, bulk=100.0, fibers={})
    F = np.diag([1.04, 1.0, 1.0])
    for n in (2, 3):
        points, grad, p, forces, energy = patch(m, F, n)
        np.testing.assert_allclose(grad, np.broadcast_to(F, grad.shape), atol=1e-12)
        assert np.isfinite(p).all() and np.isfinite(energy)
        assert forces.shape == points.shape
        np.testing.assert_allclose(forces.sum(axis=0), np.zeros(3), atol=1e-10)
    r = solve(m, "uniaxial", 0.02, n=2, increments=2, clamp=True)
    assert r.newton_iterations and max(r.newton_final_residuals) < 1e-5
    assert np.isfinite(r.integrated_energy)


def test_validator_live_kinematic_and_affine_benchmark():
    model = MaterialModel(COMPRESSIBLE, 2, 0.0)
    v = Validator(
        is_compressible=True,
        robustness=False,
        benchmark=True,
        validation_ranges={
            "uniaxial": {"min": 1.0, "max": 1.04},
            "biaxial": {"min": 1.0, "max": 1.0},
            "shear": {"min": 0.0, "max": 0.0},
        },
    )
    v.validate_pareto_front([model])
    assert model.fe_kinematic_status is True, model.fe_kinematic_reason
    assert model.fe_benchmark_status is True, model.fe_benchmark_reason
    assert model.fe_robustness_status is None
    assert model.fe_convergence_status is None


def test_singular_invalid_material_fails_closed():
    model = MaterialModel("W = log(-J(C(X0_Mat3)))", 2, 0.1)
    v = Validator(kinematic=True, robustness=False, benchmark=False)
    v.validate_pareto_front([model])
    assert model.fe_kinematic_status is False
    assert model.passed_validation is False


def test_cube_dof_topology():
    for n in (2, 3, 4):
        xyz, cells = cube(n)
        assert xyz.shape == (n**3, 3)
        assert cells.shape == ((n - 1) ** 3, 8)


@pytest.mark.parametrize(
    "profile,expression,compressible,fibers",
    [
        ("incompressible_isotropic", ISOCHORIC, False, ()),
        (
            "incompressible_anisotropic",
            ISOCHORIC + "+0.1*(I4(C(X0_Mat3),X1_Vec3)-1)**2",
            False,
            ((1, 0, 0),),
        ),
        (
            "incompressible_anisotropic_dispersive",
            ISOCHORIC + "+0.02*(I4_star(C(X0_Mat3),X1_Vec3,0.1)-1)**2"
            "+0.05*I8(C(X0_Mat3),X1_Vec3,X2_Vec3)**2",
            False,
            ((1, 0, 0), (0, 1, 0)),
        ),
        ("compressible_isotropic", COMPRESSIBLE, True, ()),
    ],
)
def test_all_material_profiles_have_real_3d_fe_equilibrium(
    profile, expression, compressible, fibers
):
    model = MaterialModel(expression, 3, 0.01)
    material = FEMMaterial(
        model,
        compressible=compressible,
        bulk=100.0,
        fibers={f"X{i}_Vec3": np.array(a, dtype=float) for i, a in enumerate(fibers, 1)},
    )
    result = solve(material, "uniaxial", 0.01, n=2, increments=2, clamp=True)
    assert np.isfinite(result.integrated_energy), profile
    assert max(result.newton_final_residuals) < 1e-5, profile
    assert result.stress.shape == (1, 8, 3, 3)
