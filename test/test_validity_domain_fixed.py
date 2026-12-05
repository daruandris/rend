"""Fixed-domain scan regressions, independent of Rust screening bounds."""

from types import SimpleNamespace

import numpy as np
import pytest

from rend.validity_domain import FIXED_RANGES, _sample_check, deformation, inspect_model


@pytest.mark.parametrize(
    "profile,fibers,expected_modes",
    [
        ("incompressible_isotropic", (), 4),
        ("incompressible_anisotropic", ((1, 0, 0),), 4),
        ("incompressible_anisotropic_dispersive", ((1, 0, 0), (0, 1, 0)), 4),
        ("compressible_isotropic", (), 5),
        ("compressible_cubic", ((1, 0, 0), (0, 1, 0), (0, 0, 1)), 5),
    ],
)
def test_all_profiles_use_fixed_windows(profile, fibers, expected_modes):
    model = SimpleNamespace(
        get_numpy_function=lambda: lambda **kw: 0.5 * np.sum(kw["X0_Mat3"] ** 2)
    )
    disabled = SimpleNamespace(
        stress=False,
        tangent=False,
        stress_covariance=False,
        objectivity=False,
        material_symmetry=False,
    )
    report = inspect_model(model, profile=profile, fibers=fibers)
    assert len(report["paths"]) == expected_modes
    for mode, item in report["paths"].items():
        expected = FIXED_RANGES[mode]
        assert item["scanned_interval"] == list(expected)
        assert item["sampled_passing_intervals"]["finite_energy"] == list(expected)
        for x in expected:
            assert np.linalg.det(deformation(mode, x, profile.startswith("compressible"))) > 0


def test_scan_check_is_unit_invariant():
    F = np.diag([1.2, 0.8, 1.1])
    for kind in (
        "finite_energy",
        "finite_stress",
        "finite_tangent",
        "stress_covariance",
        "frame_indifference",
    ):

        def func(mu):
            return lambda **kw: mu * float(np.sum(np.asarray(kw["X0_Mat3"]) ** 2))

        a = _sample_check(
            func(1.0),
            F,
            {},
            compressible=True,
            kind=kind,
            scale=1.0,
            profile="compressible_isotropic",
        )
        b = _sample_check(
            func(1000.0),
            F,
            {},
            compressible=True,
            kind=kind,
            scale=1000.0,
            profile="compressible_isotropic",
        )
        assert a[0] == b[0], kind


def test_stress_covariance_rejects_nonobjective_energy_in_any_unit():
    F = np.diag([1.2, 1.0, 1.0])
    for scale in (1.0, 1000.0):

        def nonobjective(**kwargs):
            return scale * kwargs["X0_Mat3"][0, 0]

        passed, _ = _sample_check(
            nonobjective,
            F,
            {},
            compressible=True,
            kind="stress_covariance",
            scale=scale,
            profile="compressible_isotropic",
        )
        assert passed is False


def test_common_applicability_is_intersection_and_reports_original_coverage(monkeypatch):
    import rend.validity_domain as domain

    real_check = domain._sample_check

    def isolated_energy_check(func, F, fibers, *, compressible, kind, scale, profile):
        if kind != "finite_energy":
            return True, "isolated energy bracket test"
        return real_check(
            func, F, fibers, compressible=compressible, kind=kind, scale=scale, profile=profile
        )

    monkeypatch.setattr(domain, "_sample_check", isolated_energy_check)
    model = SimpleNamespace(
        get_numpy_function=lambda: lambda **kw: np.sqrt(1.5 - kw["X0_Mat3"][0, 0])
    )
    # The model fails before the fixed scan's upper endpoint; it passes its
    # original interval only if that interval lies inside the scanned region.
    report = inspect_model(
        model,
        profile="compressible_isotropic",
        original_ranges={"uniaxial": {"min": 0.8, "max": 1.2}},
    )
    path = report["paths"]["uniaxial"]
    assert path["original_interval"] == [0.8, 1.2]
    assert path["covers_original"] is True
    assert path["applicable_interval"][1] < 1.5
    report = inspect_model(
        model,
        profile="compressible_isotropic",
        original_ranges={"uniaxial": {"min": 0.8, "max": 1.8}},
    )
    assert report["paths"]["uniaxial"]["covers_original"] is False


def test_volumetric_original_stretch_range_converts_to_J():
    model = SimpleNamespace(
        get_numpy_function=lambda: lambda **kw: float(np.sum(kw["X0_Mat3"] ** 2))
    )
    disabled = SimpleNamespace(
        stress=False,
        tangent=False,
        stress_covariance=False,
        objectivity=False,
        material_symmetry=False,
    )
    result = inspect_model(
        model,
        profile="compressible_isotropic",
        original_ranges={"volumetric": {"min": 0.8, "max": 1.2}},
    )
    np.testing.assert_allclose(result["paths"]["volumetric"]["original_interval"], [0.8**3, 1.2**3])
    assert result["paths"]["volumetric"]["covers_original"] is True


def test_common_interval_uses_all_enabled_checks(monkeypatch):
    import rend.validity_domain as domain

    def artificial_check(func, F, fibers, *, compressible, kind, scale, profile):
        x = float(F[0, 0])
        if kind == "finite_energy":
            return (x >= 0.4, "low bound")
        if kind == "finite_stress":
            return (x <= 3.0, "upper bound")
        return True, ""

    monkeypatch.setattr(domain, "_sample_check", artificial_check)
    model = SimpleNamespace(get_numpy_function=lambda: lambda **kw: 1.0)
    disabled = SimpleNamespace(
        stress=True,
        tangent=False,
        stress_covariance=False,
        objectivity=False,
        material_symmetry=False,
    )
    result = domain.inspect_model(
        model,
        profile="compressible_isotropic",
        original_ranges={"uniaxial": {"min": 0.8, "max": 1.2}},
    )
    path = result["paths"]["uniaxial"]
    lo, hi = path["applicable_interval"]
    assert 0.4 <= lo < 0.8
    assert 1.2 < hi <= 3.0
    assert path["covers_original"] is True
    assert lo == path["sampled_passing_intervals"]["finite_energy"][0]
    assert hi == path["sampled_passing_intervals"]["finite_stress"][1]


def test_extreme_fixed_windows_cover_treloar_and_remain_unitless():
    assert FIXED_RANGES["biaxial"][1] >= 7.61
    assert FIXED_RANGES["uniaxial"][0] > 0
    assert FIXED_RANGES["planar"][0] > 0
    assert FIXED_RANGES["volumetric"][0] > 0
    assert FIXED_RANGES["shear"][0] < 0 < FIXED_RANGES["shear"][1]


def test_generic_biaxial_scan_checks_mixed_biaxial_paths(monkeypatch):
    import rend.validity_domain as domain

    recorded = []

    def check(func, F, fibers, *, compressible, kind, scale, profile):
        if kind == "finite_energy":
            recorded.append(np.asarray(F).copy())
        return True, "sampled"

    monkeypatch.setattr(domain, "_sample_check", check)
    model = SimpleNamespace(get_numpy_function=lambda: lambda **kw: 0.0)
    domain.inspect_model(model, profile="incompressible_anisotropic", fibers=((0.0, 1.0, 0.0),))
    assert any(
        np.allclose(np.diag(F), [1.0, 2.154434690, 1 / 2.154434690], rtol=1e-5) for F in recorded
    )
    assert any(
        np.allclose(np.diag(F), [2.154434690, 1.0, 1 / 2.154434690], rtol=1e-5) for F in recorded
    )


def test_fixed_window_does_not_auto_expand_past_extreme_bounds(monkeypatch):
    import rend.validity_domain as domain

    monkeypatch.setattr(domain, "_sample_check", lambda *a, **kw: (True, "sampled"))
    model = SimpleNamespace(get_numpy_function=lambda: lambda **kw: 0.0)
    limit = FIXED_RANGES["biaxial"][1]
    report = domain.inspect_model(
        model,
        profile="incompressible_isotropic",
        original_ranges={"biaxial": {"min": 1.0, "max": limit * 2}},
    )
    assert report["paths"]["biaxial"]["scanned_interval"][1] == limit
    assert report["paths"]["biaxial"]["covers_original"] is False


def test_extreme_shear_has_small_strain_samples_and_original_endpoint():
    from rend.validity_domain import _segments

    grid = _segments(-1000.0, 1000.0, 0.0, "shear", [-0.5, 0.5])
    assert grid["lower"][0] == grid["upper"][0] == 0.0
    assert -0.5 in grid["lower"] and 0.5 in grid["upper"]
    assert any(0.0 < x < 0.1 for x in grid["upper"])
    assert grid["upper"][-1] == 1000.0 and grid["lower"][-1] == -1000.0


def test_original_biaxial_endpoint_is_sampled_without_expanding_window():
    from rend.validity_domain import _segments

    lo, hi = FIXED_RANGES["biaxial"]
    grid = _segments(lo, hi, 1.0, "biaxial", [1.0, 4.4454])
    assert 4.4454 in grid["upper"]
    assert grid["upper"][-1] == hi
