"""Every documented example independently constructs a valid public API call."""

from __future__ import annotations

import runpy
import shutil
from pathlib import Path

import pytest

from rend import DiscoveryResult, FEChecks, MaterialProfile, MaterialRegressor, ValidationRanges
from rend.input_validation import validate_csv

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
NAMES = (
    "treloar",
    "fiber_composit",
    "reinforced_membran",
    "soft_elastometer",
    "foam",
    "soft_beam",
)


class Probe:
    calls = []

    def __init__(self, **kwargs):
        self.calls.append(kwargs)

    @classmethod
    def advanced(cls, *, search, **kwargs):
        return cls(_search=search, **kwargs)

    def run(self):
        return DiscoveryResult((), None, 0)


@pytest.mark.parametrize("name", NAMES)
def test_independent_example(name, monkeypatch, tmp_path):
    import rend

    Probe.calls.clear()
    monkeypatch.setattr(rend, "MaterialRegressor", Probe)
    script = shutil.copyfile(EXAMPLES / f"{name}.py", tmp_path / f"{name}.py")
    namespace = runpy.run_path(str(script), run_name="__main__")
    assert len(Probe.calls) == 1
    cfg = Probe.calls[0]
    assert isinstance(cfg["profile"], MaterialProfile)
    assert isinstance(cfg["validation_ranges"], ValidationRanges)
    cfg["validation_ranges"].validate(cfg["profile"])
    assert cfg["csv_path"] == tmp_path / namespace["CSV"]
    assert cfg["max_generations"] > 0
    expected_generations = {
        "treloar": 5000,
        "fiber_composit": 3000,
        "reinforced_membran": 1200,
        "foam": 5000,
    }.get(name)
    if expected_generations is not None:
        assert cfg["max_generations"] == expected_generations
    assert cfg["live_plot"] is False
    assert not ({"run_float64", "binary_dir", "results_dir"} & cfg.keys())
    assert "validity_scan" not in cfg
    if cfg["profile"].anisotropic:
        assert cfg["material_directions"]
    if cfg.get("search_checks") and cfg["search_checks"].strong_ellipticity:
        assert 0.005 <= cfg["search_checks"].strong_ellipticity.step <= 0.15


@pytest.mark.parametrize(
    ("name", "csv_name", "local_name", "count"),
    [
        ("treloar", "treloar.csv", "treloar.csv", 240),
        ("fiber_composit", "fiber_composit.csv", "fiber_composit.csv", 199),
        ("reinforced_membran", "reinforced_membran.csv", "reinforced_membran.csv", 305),
        ("soft_elastometer", "elastomer.csv", "elastomer.csv", 512),
        ("foam", "foam.csv", "foam.csv", 162),
        ("foam", "foam_mid.csv", "foam.csv", 162),
        ("soft_beam", "bcc.csv", "bcc.csv", 653),
    ],
)
def test_bundled_example_data(name, csv_name, local_name, count, monkeypatch, tmp_path):
    def preflight(regressor):
        rows = validate_csv(
            regressor.csv_path,
            profile=regressor.profile.value,
            is_compressible=regressor.profile.compressible,
            config=regressor.request,
            stress_unit=regressor.stress_unit.value,
        )
        assert len(rows) == count
        if name == "treloar":
            planar = [row for row in rows if row["test_type"] == "planar"]
            assert len(planar) == 80
            assert planar[0] == {
                "test_type": "planar",
                "tag": "pure_shear",
                "stretches": [1.0],
                "stresses": [0.0],
            }
            assert planar[-1]["stretches"] == pytest.approx([4.92793])
            assert planar[-1]["stresses"] == pytest.approx([1.7964156413])
            assert all(row["test_type"] != "shear" for row in rows)
        return DiscoveryResult((), None, 0)

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(MaterialRegressor, "run", preflight)
    script = shutil.copyfile(EXAMPLES / f"{name}.py", tmp_path / f"{name}.py")
    shutil.copyfile(EXAMPLES / "data" / csv_name, tmp_path / local_name)
    runpy.run_path(str(script), run_name="__main__")


def test_full_validation_and_uhyper(monkeypatch):
    import rend

    Probe.calls.clear()
    monkeypatch.setattr(rend, "MaterialRegressor", Probe)
    runpy.run_path(str(EXAMPLES / "treloar.py"), run_name="__main__")
    cfg = Probe.calls[-1]
    c = cfg["post_search_checks"].constitutive
    assert all(
        getattr(c, name)
        for name in (
            "stress",
            "tangent",
            "objectivity",
            "stress_covariance",
            "material_symmetry",
            "reference",
            "domain",
        )
    )
    assert cfg["export_json"] and cfg["export_uhyper"]
    assert cfg["search_checks"].reference_stability
    assert cfg["search_checks"].strong_ellipticity is not None
    assert isinstance(cfg["post_search_checks"].fe, FEChecks)
    assert all(vars(cfg["post_search_checks"].fe).values())


def test_exploratory_case_has_no_optional_checks(monkeypatch):
    import rend

    Probe.calls.clear()
    monkeypatch.setattr(rend, "MaterialRegressor", Probe)
    runpy.run_path(str(EXAMPLES / "soft_elastometer.py"), run_name="__main__")
    cfg = Probe.calls[-1]
    assert "search_checks" not in cfg
    assert "post_search_checks" not in cfg
    assert not any(cfg.get(k, False) for k in ("export_json", "export_uhyper"))


def test_foam_explicitly_enables_softplus(monkeypatch):
    import rend

    Probe.calls.clear()
    monkeypatch.setattr(rend, "MaterialRegressor", Probe)
    runpy.run_path(str(EXAMPLES / "foam.py"), run_name="__main__")
    from rend import Operator

    assert Operator.SOFTPLUS in Probe.calls[-1]["_search"].add_operators
