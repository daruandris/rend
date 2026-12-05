"""Regression checks for phase separation, weights, warnings and material axes."""

from types import SimpleNamespace
import numpy as np
import pytest

from rend import (
    MaterialRegressor,
    MaterialProfile,
    StressUnit,
    ValidationRanges,
    DeformationRange,
    SearchPhysicsChecks,
    StrongEllipticityCheck,
    PostSearchChecks,
    ConstitutiveChecks,
)
from rend.console import Logger
from rend.constitutive import ConstitutiveVerifier, _material_symmetry_rotations, _balanced_states
from rend.validity_domain import inspect_model


def _ranges():
    return ValidationRanges(
        uniaxial=DeformationRange(0.9, 1.3),
        biaxial=DeformationRange(0.9, 1.2),
        planar=DeformationRange(0.95, 1.2),
        shear=DeformationRange(-0.1, 0.2),
    )


def _config(profile=MaterialProfile.INCOMPRESSIBLE_ISOTROPIC, **kwargs):
    return MaterialRegressor(
        csv_path="no_file_needed_until_run.csv",
        profile=profile,
        stress_unit=StressUnit.MPA,
        max_generations=5,
        target_mse=1e-3,
        validation_ranges=_ranges(),
        **kwargs,
    )


def test_unweighted_is_default_and_explicit_opt_in():
    reg = _config()
    assert reg.edge_weighting is None
    assert reg.group_weighting is None
    assert reg.request["weight_head_pct"] == 0
    assert reg.request["weight_tail_pct"] == 0
    assert reg.request["weight_head_mult"] == 1
    assert reg.request["weight_tail_mult"] == 1
    rows = [{"test_type": "uniaxial", "tag": "curve", "stresses": [float(k)]} for k in range(100)]
    assert all(x["weight"] == 1.0 for x in reg._weighted_rows(rows))


def test_search_and_post_search_settings_do_not_leak_into_one_another():
    active = _config(
        search_checks=SearchPhysicsChecks(
            strong_ellipticity=StrongEllipticityCheck(step=0.03),
            reference_stability=True,
        ),
        post_search_checks=PostSearchChecks(constitutive=ConstitutiveChecks(stress=False)),
    )
    assert active.request["check_strong_ellipticity"] is True
    assert active.request["check_reference_stability"] is True
    assert active.request["validation_ellipticity_step"] == pytest.approx(0.03)
    assert active.constitutive_checks.stress is False
    assert active.fe is None
    inactive = _config()
    assert inactive.request["check_strong_ellipticity"] is False
    assert inactive.request["check_reference_stability"] is False
    assert inactive.constitutive_checks is None
    assert inactive.fe is None
    for legacy in ("run_fe", "constitutive_checks", "fiber_directions", "ellipticity_step"):
        with pytest.raises(TypeError):
            _config(**{legacy: False})


def test_wrong_material_axes_rejected():
    with pytest.raises(ValueError, match="Isotropic"):
        _config(material_directions=((1.0, 0.0, 0.0),))
    with pytest.raises(ValueError, match="requires material_directions"):
        _config(profile=MaterialProfile.INCOMPRESSIBLE_ANISOTROPIC)
    with pytest.raises(ValueError, match="orthonormal"):
        _config(
            profile=MaterialProfile.COMPRESSIBLE_CUBIC,
            material_directions=((1.0, 0.0, 0.0), (0.2, np.sqrt(0.96), 0.0), (0.0, 0.0, 1.0)),
        )


def test_logger_deduplicates_and_keeps_data_warning(capsys):
    log = Logger(verbose=True)
    log.warning("same input convention")
    log.warning("same input convention")
    log.warning("different input convention")
    out = capsys.readouterr().out
    assert out.count("same input convention") == 1
    assert out.count("different input convention") == 1


def test_material_state_budget_covers_every_loading_family():
    config = {
        "validation_ranges": {
            name: {"min": 0.9, "max": 1.1} for name in ("uniaxial", "biaxial", "planar", "shear")
        },
        "disabled_validation_modes": ("volumetric",),
    }
    a = np.array([1.0, 1.0, 0.0]) / np.sqrt(2.0)
    states = _balanced_states(config, False, (a,), 12)
    kinds = {label for label, _ in states}
    assert {
        "identity",
        "uniaxial",
        "biaxial",
        "planar",
        "shear",
        "material_uniaxial",
        "material_biaxial",
        "material_planar",
        "material_shear",
    } <= kinds
    # A material-aligned stretch is genuinely off the global principal axes.
    assert any(abs(f[0, 1]) > 1e-5 for label, f in states if label == "material_uniaxial")
    assert all(np.linalg.det(f) > 0 for _, f in states)


class Energy:
    def __init__(self, fun):
        self.fun = fun

    def get_numpy_function(self):
        return lambda **kwargs: self.fun(kwargs["X0_Mat3"], kwargs)


def test_anisotropic_one_fiber_rotational_symmetry_passes_and_violation_fails():
    a = np.array([1.0, 1.0, 0.0]) / np.sqrt(2.0)
    cfg = {"disabled_validation_modes": ["volumetric"]}
    checks = ConstitutiveChecks(
        stress=False,
        tangent=False,
        objectivity=False,
        stress_covariance=False,
        reference=False,
        domain=False,
        max_states=12,
    )
    verifier = ConstitutiveVerifier(
        cfg, profile="incompressible_anisotropic", material_directions=(a,), checks=checks
    )
    # I4: same under every right rotation preserving a.
    invariant = Energy(lambda F, _: float(a @ F.T @ F @ a))
    assert verifier.verify(invariant)["material_symmetry"].passed is True
    # A lab-axis-biased energy lacks transverse isotropy around the off-axis a.
    biased = Energy(lambda F, _: float(np.linalg.norm(F @ np.array([1.0, 0.0, 0.0])) ** 2))
    assert verifier.verify(biased)["material_symmetry"].passed is False


def test_dispersive_coupling_symmetry_and_ambiguous_three_axes():
    a = np.array([1.0, 0.0, 0.0])
    b = np.array([0.0, 1.0, 0.0])
    rotations = _material_symmetry_rotations("incompressible_anisotropic_dispersive", (a, b))
    assert rotations
    for R in rotations:
        assert np.allclose(R @ a, -a)
        assert np.allclose(R @ b, -b)
    # Three generic non-orthogonal axes need not yield any symmetry generator.
    arbitrary = (a, b, np.array([1.0, 1.0, 1.0]) / np.sqrt(3.0))
    assert _material_symmetry_rotations("incompressible_anisotropic_dispersive", arbitrary) == []


def test_cubic_group_matches_rotated_lattice_and_disallows_cubic_broken_model():
    angle = 0.37
    c, s = np.cos(angle), np.sin(angle)
    Q = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])
    axes = tuple(Q[:, i] for i in range(3))
    rotations = _material_symmetry_rotations("compressible_cubic", axes)
    assert len(rotations) == 24
    assert all(
        np.allclose(R.T @ R, np.eye(3), atol=1e-10) and np.linalg.det(R) > 0 for R in rotations
    )

    # A symmetric cubic invariant built from squared directional strains.
    def cubic_energy(F, _):
        C = F.T @ F
        return sum((a @ C @ a - 1.0) ** 2 for a in axes)

    cfg = {"disabled_validation_modes": ["volumetric"]}
    checks = ConstitutiveChecks(
        stress=False,
        tangent=False,
        objectivity=False,
        stress_covariance=False,
        reference=False,
        domain=False,
        max_states=15,
    )
    verifier = ConstitutiveVerifier(
        cfg, profile="compressible_cubic", material_directions=axes, checks=checks
    )
    assert verifier.verify(Energy(cubic_energy))["material_symmetry"].passed is True
    broken = Energy(lambda F, _: float((axes[0] @ F.T @ F @ axes[0] - 1.0) ** 2))
    assert verifier.verify(broken)["material_symmetry"].passed is False


def test_applicability_scan_is_independent_of_optional_post_search_options(monkeypatch):
    import rend.validity_domain as domain

    seen = set()

    def capture(func, F, fibers, *, compressible, kind, scale, profile):
        seen.add(kind)
        return True, "ok"

    monkeypatch.setattr(domain, "_sample_check", capture)
    out = inspect_model(
        Energy(lambda F, _: 0.0), profile="incompressible_anisotropic", fibers=((1.0, 0.0, 0.0),)
    )
    assert {
        "finite_energy",
        "finite_stress",
        "finite_tangent",
        "stress_covariance",
        "frame_indifference",
        "sampled_strong_ellipticity",
        "material_symmetry",
    } <= seen
    assert out["paths"]["uniaxial"]["orientation_samples"] == 4


def test_applicability_never_mistakes_anisotropy_for_isotropy(monkeypatch):
    """Anisotropic names include 'isotropic' as a substring; avoid false right-rotation tests."""
    import rend.validity_domain as domain

    a = np.array([1.0, 1.0, 0.0]) / np.sqrt(2.0)
    captured = []
    real = domain._sample_check

    def capture(func, F, fibers, *, compressible, kind, scale, profile):
        if kind == "material_symmetry":
            ok, msg = real(
                func, F, fibers, compressible=compressible, kind=kind, scale=scale, profile=profile
            )
            captured.append((ok, msg))
            return ok, msg
        return True, "ok"

    monkeypatch.setattr(domain, "_sample_check", capture)
    # Valid directional invariant around an off-axis material direction.
    energy = Energy(lambda F, _: float(a @ F.T @ F @ a))
    out = domain.inspect_model(energy, profile="incompressible_anisotropic", fibers=(a,))
    assert "material_symmetry" in out["checks"]
    assert captured and all(ok is True for ok, _ in captured)
    # No isotropic right-rotation invariance is imposed on anisotropic laws.


def test_dispersive_applicability_does_not_impose_isotropy(monkeypatch):
    import rend.validity_domain as domain

    a = np.array([1.0, 0.0, 0.0])
    b = np.array([0.0, 1.0, 0.0])
    seen = []
    real = domain._sample_check

    def capture(func, F, fibers, *, compressible, kind, scale, profile):
        if kind == "material_symmetry":
            ok, msg = real(
                func, F, fibers, compressible=compressible, kind=kind, scale=scale, profile=profile
            )
            seen.append(ok)
            return ok, msg
        return True, "ok"

    monkeypatch.setattr(domain, "_sample_check", capture)
    # Squared I8-like coupling remains invariant when both directions reverse.
    law = Energy(lambda F, _: float((a @ F.T @ F @ b) ** 2))
    domain.inspect_model(law, profile="incompressible_anisotropic_dispersive", fibers=(a, b))
    assert seen and all(ok is True for ok in seen)


@pytest.mark.parametrize("planar", [None, DeformationRange(0.8, 1.4)])
def test_planar_probe_range_is_explicit(planar):
    reg = MaterialRegressor(
        csv_path="not_needed.csv",
        profile=MaterialProfile.INCOMPRESSIBLE_ISOTROPIC,
        stress_unit=StressUnit.MPA,
        max_generations=2,
        target_mse=1e-4,
        validation_ranges=ValidationRanges(
            uniaxial=None, biaxial=None, planar=planar, shear=DeformationRange(-0.2, 0.2)
        ),
    )
    if planar is None:
        assert "planar" in reg.request["disabled_validation_modes"]
        assert "planar" not in reg.request["validation_ranges"]
    else:
        assert "planar" not in reg.request["disabled_validation_modes"]
        assert reg.request["validation_ranges"]["planar"] == {"min": 0.8, "max": 1.4}
    assert reg.request["validation_ranges"]["shear"] == {"min": -0.2, "max": 0.2}


def test_known_symmetry_only_uses_material_directions():
    axes = (np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0]))
    # Known single-fiber transverse isotropy may be checked automatically.
    assert _material_symmetry_rotations("incompressible_anisotropic", axes[:1])
    # No unsupported group may be imposed on arbitrary non-orthogonal axes.
    arbitrary = (
        np.array([1.0, 0.0, 0.0]),
        np.array([1.0, 1.0, 1.0]) / np.sqrt(3.0),
        np.array([0.0, 1.0, 2.0]) / np.sqrt(5.0),
    )
    assert not _material_symmetry_rotations("incompressible_anisotropic_dispersive", arbitrary)
