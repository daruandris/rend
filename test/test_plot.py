"""Numerical plotting primitives and headless rendering (no GUI focus assertions)."""

import base64
import math
from types import SimpleNamespace

import numpy as np
import pytest

from rend.plot import MultiPlotter, compute_stress, generate_deformation


def test_uniaxial_incompressible_deformation_preserves_volume():
    f = generate_deformation("uniaxial", 1.5, "a", False)
    assert np.linalg.det(f) == pytest.approx(1.0)
    assert f[0, 0] == pytest.approx(1.5)


def test_explicit_anisotropic_lateral_deformations_are_respected():
    f = generate_deformation("uniaxial", 1.4, "a", False, exact_stretches=[1.4, 0.9])
    assert f[1, 1] == pytest.approx(0.9)
    assert np.linalg.det(f) == pytest.approx(1)


@pytest.mark.parametrize(
    "tag,coords",
    [
        ("fs", (0, 1)),
        ("fn", (0, 2)),
        ("sf", (1, 0)),
        ("sn", (1, 2)),
        ("nf", (2, 0)),
        ("ns", (2, 1)),
    ],
)
def test_shear_axis_per_tag(tag, coords):
    f = generate_deformation("shear", 0.25, tag, False)
    assert f[coords] == pytest.approx(0.25)
    assert np.linalg.det(f) == pytest.approx(1)

    def energy(X0_Mat3):
        return 0.5 * X0_Mat3[coords] ** 2

    assert compute_stress(energy, f, "shear", tag, False, {}) == pytest.approx(0.25)


@pytest.mark.parametrize("lam", [0.8, 1.0, 1.2])
def test_incompressible_planar_neo_hookean(lam):
    f = generate_deformation("planar", lam, "any tag", False)
    np.testing.assert_allclose(f, np.diag([lam, 1.0, 1.0 / lam]))
    mu = 2.0

    def energy(X0_Mat3):
        return mu / 2 * (np.sum(X0_Mat3**2) - 3)

    p11 = compute_stress(energy, f, "planar", "any tag", False, {}, eps=1e-5)
    assert p11 == pytest.approx(mu * (lam - lam**-3), abs=1e-8)
    q = mu / lam**2
    assert (mu * f - q * np.linalg.inv(f).T)[1, 1] == pytest.approx(mu * (1 - lam**-2))
    if lam != 1.0:
        assert mu * (1 - lam**-2) != 0.0


def compressible_planar_energy(X0_Mat3):
    j = np.linalg.det(X0_Mat3)
    return np.sum(X0_Mat3**2) - 3 - 2 * np.log(j) + 10 / 2 * (j - 1) ** 2


def planar_p11(lam, t):
    return 2 * (lam - 1 / lam) + 10 * (lam * t - 1) * t


@pytest.mark.parametrize("lam,t", [(0.8, 1.08), (1.2, 0.91)])
def test_compressible_planar_derivative_holds_recorded_thickness(lam, t):
    f = generate_deformation("planar", lam, "any tag", True, [lam, 1.0000005, t])
    np.testing.assert_allclose(f, np.diag([lam, 1, t]))
    assert np.linalg.det(f) == pytest.approx(lam * t)
    p11 = compute_stress(compressible_planar_energy, f, "planar", "any tag", True, {}, eps=1e-5)
    assert p11 == pytest.approx(planar_p11(lam, t), abs=1e-8)
    p33 = 2 * (t - 1 / t) + 10 * (lam * t - 1) * lam
    assert p11 != pytest.approx(planar_p11(lam, t) - 0.4 * p33)


def test_planar_plot_and_measured_scores(monkeypatch):
    import matplotlib.pyplot as plt

    rows = [
        {
            "test_type": "planar",
            "tag": "curve",
            "stretches": [lam, 1.0, t],
            "stresses": [planar_p11(lam, t)],
        }
        for lam, t in ((0.8, 1.08), (1.0, 1.0), (1.2, 0.91))
    ]
    plotter = MultiPlotter(True, rows)
    model = SimpleNamespace(get_numpy_function=lambda: compressible_planar_energy)
    assert plotter.active_modes == ["planar"]
    assert set(plotter.data) == {"planar"}
    x, predictions = plotter._predictions(model, "planar", "curve", 100)
    np.testing.assert_allclose(x, [0.8, 1.0, 1.2])
    np.testing.assert_allclose(predictions, [row["stresses"][0] for row in rows], atol=3e-6)
    observed, predicted = plotter._predictions_at_measurements(model, "planar", "curve")
    assert len(observed) == len(predicted) == 3
    scores = plotter.compute_r2_scores(model)
    assert scores["global"] == pytest.approx(1.0)
    assert scores["modes"]["planar"] == pytest.approx(1.0)
    assert scores["tags"]["planar"]["curve"] == pytest.approx(1.0)
    assert base64.b64decode(plotter.get_single_model_plot_base64(model)).startswith(b"\x89PNG")
    monkeypatch.setattr(plt, "show", lambda *args, **kwargs: None)
    try:
        plotter._open_live()
        assert ("planar", "curve") in plotter.predicted_lines
    finally:
        plt.close(plotter.fig)


def test_planar_requires_positive_stretch_and_explicit_compressible_thickness():
    with pytest.raises(ValueError):
        generate_deformation("planar", 0.0, "compression", False)
    with pytest.raises(ValueError, match="thickness"):
        generate_deformation("planar", 1.2, "tension", True)
    np.testing.assert_allclose(
        generate_deformation("shear", -0.2, "pure_shear", False),
        [[1.0, -0.2, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
    )


def test_incompressible_planar_plot_interpolates_axial_stretch():
    rows = [
        {"test_type": "planar", "tag": "curve", "stretches": [lam], "stresses": [lam - lam**-3]}
        for lam in (0.8, 1.2)
    ]
    plotter = MultiPlotter(False, rows)

    def energy(X0_Mat3):
        return 0.5 * np.sum(X0_Mat3**2)

    model = SimpleNamespace(get_numpy_function=lambda: energy)
    x, predictions = plotter._predictions(model, "planar", "curve", 5)
    np.testing.assert_allclose(x, np.linspace(0.8, 1.2, 5))
    np.testing.assert_allclose(predictions, x - x**-3, atol=1e-5)


def test_volumetric_deformation_determinant_matches_j():
    f = generate_deformation("volumetric", 0.729, "a", True)
    assert np.linalg.det(f) == pytest.approx(0.729)


def test_stress_derivative_for_quadratic_energy():
    # W(F)=0.5 F:F, so dW/dF11=F11 in compressible uniaxial loading.
    def energy(X0_Mat3, **_):
        return 0.5 * np.sum(X0_Mat3**2)

    f = generate_deformation("uniaxial", 1.2, "a", True)
    value = compute_stress(energy, f, "uniaxial", "a", True, {})
    assert value == pytest.approx(1.2, abs=1e-9)


def test_undefined_stress_is_nan_not_an_exception():
    def broken(**kwargs):
        raise ZeroDivisionError("singularity")

    f = np.eye(3)
    assert math.isnan(compute_stress(broken, f, "shear", "fs", False, {}))


def test_plotter_is_lazy_and_respects_units(rows):
    plotter = MultiPlotter(False, rows, stress_unit="kPa")
    assert plotter.fig is None
    assert "shear" in plotter.active_modes
    assert "uniaxial" in plotter.active_modes
    assert plotter.stress_unit == "kPa"


def test_report_figure_is_headless_and_does_not_create_pyplot_window(rows, fake_model):
    import matplotlib.pyplot as plt

    plotter = MultiPlotter(False, rows, stress_unit="MPa")
    before = tuple(plt.get_fignums())
    data = plotter.get_single_model_plot_base64(fake_model)
    assert base64.b64decode(data).startswith(b"\x89PNG\r\n\x1a\n")
    assert tuple(plt.get_fignums()) == before
    assert plotter.fig is None


def test_unavailable_plot_formula_returns_empty_string(rows):
    plotter = MultiPlotter(False, rows)

    class InvalidModel:
        def get_numpy_function(self):
            return None

    assert plotter.get_single_model_plot_base64(InvalidModel()) == ""


def test_agg_backend_never_calls_show(rows, fake_model, monkeypatch):
    """CI uses Agg; live updates must not try to open a nonexistent GUI."""
    import matplotlib.pyplot as plt

    assert plt.get_backend().lower() == "agg"

    show_calls = []
    monkeypatch.setattr(plt, "show", lambda **kwargs: show_calls.append(kwargs))
    plotter = MultiPlotter(False, rows)
    try:
        plotter.update_live(1, 0.02, r"\exp(x)", fake_model)
        assert show_calls == []
    finally:
        plotter.finish_live(0)
        plt.close("all")


def test_live_equation_uses_matplotlib_mathtext_without_new_figure(rows, fake_model):
    import matplotlib.pyplot as plt

    plotter = MultiPlotter(False, rows)
    try:
        plotter.update_live(1, 0.02, r"\exp(x) + \frac{1}{2}", fake_model)
        fig = plotter.fig
        assert fig is not None
        assert "$W = " in plotter._equation_title.get_text()
        lines = dict(plotter.predicted_lines)
        plotter.update_live(2, 0.01, r"\sqrt{x}", fake_model)
        assert plotter.fig is fig
        assert all(plotter.predicted_lines[k] is line for k, line in lines.items())
    finally:
        plotter.finish_live(0)
        plt.close("all")


def test_unsupported_latex_must_not_crash_live_rendering(rows, fake_model):
    import matplotlib.pyplot as plt

    plotter = MultiPlotter(False, rows)
    try:
        plotter.update_live(1, 1.0, r"\notarealmathcommand{x}", fake_model)
        assert plotter._equation_title.get_text() == "Generation 1  |  MSE 1"
    finally:
        plotter.finish_live(0)
        plt.close("all")


def test_manually_closed_live_plot_does_not_reopen(rows, fake_model):
    import matplotlib.pyplot as plt

    plotter = MultiPlotter(False, rows)
    try:
        plotter.update_live(1, 0.2, r"x", fake_model)
        fig = plotter.fig
        plt.close(fig)
        plotter.update_live(2, 0.1, r"x", fake_model)
        assert not plt.fignum_exists(fig.number)
    finally:
        plotter.finish_live(0)


def test_six_panels_do_not_overlap_or_throw(fake_model):
    import matplotlib.pyplot as plt

    modes = {
        "uniaxial": ([1.0, 0.98], [0.3]),
        "biaxial": ([1.0, 1.1, 0.9], [0.2, 0.4]),
        "shear": ([0.1], [0.2]),
        "volumetric": ([1.0], [0.1]),
    }
    rows = [
        {"test_type": m, "tag": "fs", "stretches": x, "stresses": y} for m, (x, y) in modes.items()
    ]
    plotter = MultiPlotter(True, rows)
    try:
        assert len(plotter.active_modes) == 6
        plotter.update_live(1, 0.1, r"x", fake_model)
        assert len(plotter.axes) == 6
        for mode in ("uniaxial_volumetric", "biaxial_volumetric"):
            assert not plotter.axes[mode].texts
    finally:
        plotter.finish_live(0)
        plt.close("all")


def test_single_stretch_incompressible_kinematics():
    for mode in ("uniaxial", "biaxial"):
        f = generate_deformation(mode, 1.2, "1:1", False, exact_stretches=[1.2])
        assert np.linalg.det(f) == pytest.approx(1)
        if mode == "biaxial":
            assert f[1, 1] == pytest.approx(1.2)
        else:
            assert f[1, 1] == pytest.approx(1 / np.sqrt(1.2))


def test_anisotropic_uniaxial_stress_keeps_measured_lateral_stretch():
    f = generate_deformation("uniaxial", 1.4, "a", False, exact_stretches=[1.4, 0.9])

    def energy(X0_Mat3):
        return 0.5 * (X0_Mat3[0, 0] ** 2 + 4 * X0_Mat3[2, 2] ** 2)

    expected = 1.4 - 4 * f[2, 2] ** 2 / 1.4
    assert compute_stress(energy, f, "uniaxial", "a", False, {}, eps=1e-5) == pytest.approx(
        expected, abs=1e-7
    )


@pytest.mark.parametrize("compressible", [False, True])
def test_biaxial_r2_uses_both_measured_stress_components(compressible):
    rows = [
        {
            "test_type": "biaxial",
            "tag": "1:1",
            "stretches": [lam, lam] + ([1] if compressible else []),
            "stresses": [lam, lam + 2],
            "weight": 1000 if lam == 1 else 1,
        }
        for lam in (1.0, 2.0)
    ]

    def energy(X0_Mat3):
        return 0.5 * np.sum(X0_Mat3[:2, :2] ** 2)

    model = SimpleNamespace(get_numpy_function=lambda: energy)
    scores = MultiPlotter(compressible, rows).compute_r2_scores(model)
    assert scores["global"] == pytest.approx(-0.6, abs=1e-9)
    assert scores["tags"]["biaxial"]["1:1"] == pytest.approx(-0.6, abs=1e-9)


def test_r2_keeps_constant_tags_in_global_score(fake_model):
    rows = [
        {"test_type": "shear", "tag": tag, "stretches": [x], "stresses": [y]}
        for tag, x, y in (("fs", 0.1, 1), ("fs", 0.2, 1), ("sn", 0.1, 0), ("sn", 0.2, 2))
    ]
    scores = MultiPlotter(False, rows).compute_r2_scores(fake_model)
    assert np.isnan(scores["tags"]["shear"]["fs"])
    assert scores["global"] == pytest.approx(-2.0)


def test_r2_excludes_inferred_volumetric_curves(fake_model):
    rows = [
        {"test_type": "uniaxial", "tag": "a", "stretches": [lam, 1, 1], "stresses": [stress]}
        for lam, stress in ((1.0, 1.0), (1.2, 2.0))
    ]
    plotter = MultiPlotter(True, rows)
    assert "uniaxial_volumetric" in plotter.active_modes
    scores = plotter.compute_r2_scores(fake_model)
    assert "uniaxial_volumetric" not in scores["modes"]
    assert scores["global"] == pytest.approx(-9.0)


def test_volumetric_r2_uses_measured_pressure():
    rows = [
        {"test_type": "volumetric", "tag": "p", "stretches": [j], "stresses": [-2 * (j - 1)]}
        for j in (1.0, 1.1, 1.2)
    ]

    def energy(X0_Mat3):
        return (np.linalg.det(X0_Mat3) - 1) ** 2

    model = SimpleNamespace(get_numpy_function=lambda: energy)
    assert MultiPlotter(True, rows).compute_r2_scores(model)["global"] == pytest.approx(
        1.0, abs=1e-7
    )


@pytest.mark.parametrize("j", [0.8, 1.2])
def test_volumetric_pressure_uses_all_three_normal_stresses(j):
    def energy(X0_Mat3):
        return (np.linalg.det(X0_Mat3) - 1) * (X0_Mat3[1, 1] - X0_Mat3[0, 0] + 1) ** 2

    f = generate_deformation("volumetric", j, "p", True)
    pressure = compute_stress(energy, f, "volumetric", "p", True, {})
    assert pressure == pytest.approx(-1.0, abs=2e-6)
