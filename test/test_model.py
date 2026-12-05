"""Symbolic equation parsing and tensor expressions with actual JAX."""

import numpy as np
import pytest

pytest.importorskip("jax")

from rend.model import MaterialModel, eval_C, eval_E, eval_I1_bar, eval_softplus


def test_raw_equation_and_symbolic_latex():
    model = MaterialModel("W = 1 + ln(X0)", 3, 0.03)
    assert model.as_string == "W = 1 + ln(X0)"
    assert model.as_latex.startswith("W =")
    assert r"\ln" in model.as_latex
    assert model.passed_validation is None


def test_identity_strain_zero_and_isochoric_invariant_three():
    F = np.eye(3)
    np.testing.assert_allclose(eval_C(F), F)
    np.testing.assert_allclose(eval_E(F), np.zeros((3, 3)))
    assert float(eval_I1_bar(F)) == pytest.approx(3.0)


def test_constant_equation_is_evaluable():
    model = MaterialModel("W = 1", 1, 0.1)
    evaluate = model.get_numpy_function()
    assert evaluate is not None
    assert float(evaluate(X0_Mat3=np.eye(3))) == pytest.approx(1.0)


def test_unparseable_equation_is_retained_not_crashed():
    model = MaterialModel("W = sin(", 1, float("nan"))
    assert model.as_string == "W = sin("
    assert model.get_numpy_function() is None


def test_softplus_remains_finite_for_large_floats():
    for x in (-1000.0, -100.0, 0.0, 100.0, 1000.0):
        assert np.isfinite(eval_softplus(x))


def test_softplus_is_symmetric_smooth_maximum():
    from scipy.special import logsumexp

    for a, b in ((0.2, -0.5), (9.0, -2.0), (-10.0, 4.0)):
        expected = logsumexp([20.0 * a, 20.0 * b]) / 20.0
        assert np.isclose(eval_softplus(a, b), expected)
        assert np.isclose(eval_softplus(a, b), eval_softplus(b, a))


def test_softplus_gradient_and_curvature():
    from scipy.special import expit

    a, b = 0.3, -0.2
    h = 1e-4

    def f(x):
        return float(eval_softplus(x, b))

    first = (f(a + h) - f(a - h)) / (2 * h)
    second = (f(a + h) - 2 * f(a) + f(a - h)) / h**2
    w = expit(20 * (a - b))
    assert np.isclose(first, w, rtol=1e-5)
    assert np.isclose(second, 20 * w * (1 - w), rtol=2e-3)


@pytest.mark.parametrize(
    "a,b", [(0.3, -0.2), (0.2, 0.2), (-2.0, 0.0), (1000.0, -1000.0), (-35.5, 0.0)]
)
def test_softplus_complex_step(a, b):
    from scipy.special import expit

    h = 1e-25
    with np.errstate(all="raise"):
        actual = eval_softplus(a, b)
        da = eval_softplus(a + 1j * h, b)
        db = eval_softplus(a, b + 1j * h)
    np.testing.assert_allclose(da.real, actual, rtol=1e-12, atol=0)
    np.testing.assert_allclose(db.real, actual, rtol=1e-12, atol=0)
    np.testing.assert_allclose(da.imag / h, expit(20 * (a - b)), rtol=1e-12, atol=1e-300)
    np.testing.assert_allclose(db.imag / h, expit(20 * (b - a)), rtol=1e-12, atol=1e-300)


def test_softplus_complex_broadcast():
    a = np.array([[-2.0], [0.2], [1000.0]])
    b = np.array([0.0, 0.2, -1000.0])
    h = 1e-25
    from scipy.special import expit

    with np.errstate(all="raise"):
        actual = eval_softplus(a + 1j * h, b)
        expected = eval_softplus(a, b)
    np.testing.assert_allclose(actual.real, expected, rtol=1e-12, atol=0)
    np.testing.assert_allclose(actual.imag / h, expit(20 * (a - b)), rtol=1e-12, atol=1e-300)


def test_softplus_jax_derivatives():
    import jax
    import jax.numpy as jnp
    from scipy.special import expit

    b = 0.1
    for a in (-0.2, b, 0.3):
        a = jnp.asarray(a, dtype=jnp.float64)
        w = expit(20 * (float(a) - b))

        def f(x):
            return eval_softplus(x, b)

        assert float(jax.grad(f)(a)) == pytest.approx(w)
        assert float(jax.grad(jax.grad(f))(a)) == pytest.approx(20 * w * (1 - w))


def test_softplus_constitutive_stress_and_tangent():
    from rend.constitutive import ConstitutiveChecks, ConstitutiveVerifier

    model = MaterialModel(
        "W = softplus(I1_bar(X0_Mat3)-3, 0.1) - softplus(0, 0.1) + 5*(J(C(X0_Mat3))-1)**2",
        15,
        0.0,
    )
    verifier = ConstitutiveVerifier(
        {"validation_ranges": {}, "disabled_validation_modes": ["volumetric"]},
        profile="compressible_isotropic",
        checks=ConstitutiveChecks(max_states=8),
    )
    results = verifier.verify(model)
    for name in ("stress", "tangent"):
        assert results[name].passed is True, results[name].detail
        assert results[name].samples > 1
