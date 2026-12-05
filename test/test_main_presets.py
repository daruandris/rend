"""Verify that the examples opt into only the checks meaningful for each demo.

The test intentionally stubs the search engine: it tests the configuration
without running a multi-hour Rust discovery or requiring user CSV data.
"""

import pytest

from rend.api import DiscoveryResult
from rend.config import FEChecks, MaterialProfile, ValidationRanges
from rend.constitutive import ConstitutiveChecks
import rend.main as examples


class SpyRegressor:
    calls = []

    def __init__(self, **kwargs):
        self.calls.append(kwargs)

    @classmethod
    def advanced(cls, *, search, **kwargs):
        return cls(_search=search, **kwargs)

    def run(self):
        return DiscoveryResult((), None, 0)


@pytest.fixture(autouse=True)
def patch_backend(monkeypatch, tmp_path):
    SpyRegressor.calls.clear()
    monkeypatch.setattr(examples, "MaterialRegressor", SpyRegressor)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(examples, "_DATA_DIR", None)
    monkeypatch.delenv("REND_DATA_DIR", raising=False)
    data_dir = tmp_path / "examples" / "data"
    data_dir.mkdir(parents=True)
    for file_name in examples._DATASETS.values():
        (data_dir / file_name).touch()


@pytest.mark.parametrize("name", tuple(examples.RUNS))
def test_each_preset_valid_for_its_profile(name):
    examples.RUNS[name]()
    assert len(SpyRegressor.calls) == 1
    cfg = SpyRegressor.calls[0]
    assert cfg["csv_path"] == examples._csv_path(name)
    assert isinstance(cfg["profile"], MaterialProfile)
    assert isinstance(cfg["validation_ranges"], ValidationRanges)
    cfg["validation_ranges"].validate(cfg["profile"])
    assert isinstance(cfg["post_search_checks"].constitutive, ConstitutiveChecks)
    assert cfg["export_json"] is True
    assert cfg["export_uhyper"] is True
    assert cfg["export_calculix_umat"] is True
    assert cfg["max_generations"] == 500
    assert "holdout_csv_path" not in cfg
    assert "export_fortran_kernel" not in cfg
    assert "validity_scan" not in cfg
    assert (
        cfg["search_checks"].strong_ellipticity is None
        or cfg["search_checks"].strong_ellipticity.step == 0.04
    )
    assert cfg["validation_ranges"].volumetric is None
    if cfg["profile"].anisotropic:
        assert len(cfg["material_directions"]) >= 1


def test_preset_data_dir_overrides_the_checkout(monkeypatch, tmp_path):
    env_dir = tmp_path / "env"
    cli_dir = tmp_path / "cli"
    for directory in (env_dir, cli_dir):
        directory.mkdir()
        (directory / "treloar.csv").touch()
    monkeypatch.setenv("REND_DATA_DIR", str(env_dir))
    assert examples._csv_path("treloar") == env_dir / "treloar.csv"
    monkeypatch.setattr(examples, "_DATA_DIR", cli_dir)
    assert examples._csv_path("treloar") == cli_dir / "treloar.csv"


def test_treloar_uses_every_implemented_strict_check():
    examples.treloar()
    cfg = SpyRegressor.calls[-1]
    c = cfg["post_search_checks"].constitutive
    assert all(
        getattr(c, key)
        for key in (
            "stress",
            "tangent",
            "objectivity",
            "stress_covariance",
            "material_symmetry",
            "reference",
            "domain",
        )
    )
    assert not hasattr(c, "energy") and not hasattr(c, "units")
    assert cfg["search_checks"].strong_ellipticity is not None
    assert cfg["search_checks"].reference_stability
    assert isinstance(cfg["post_search_checks"].fe, FEChecks)
    assert all(
        (
            cfg["post_search_checks"].fe.kinematic,
            cfg["post_search_checks"].fe.robustness,
            cfg["post_search_checks"].fe.benchmark,
            cfg["post_search_checks"].fe.convergence,
        )
    )
    assert "export_fortran_kernel" not in cfg
    assert "holdout_csv_path" not in cfg
    assert "validity_scan" not in cfg
    assert cfg["validation_ranges"].planar is not None


def test_foam_has_domain_but_no_unwanted_fe_or_ellipticity():
    examples.asics_foam()
    cfg = SpyRegressor.calls[-1]
    assert cfg["search_checks"].strong_ellipticity is None
    assert cfg["post_search_checks"].fe is None
    assert cfg["post_search_checks"].constitutive.domain
    assert cfg["validation_ranges"].volumetric is None


def test_default_runs_standard_presets(monkeypatch):
    names = []

    def run(name):
        names.append(name)
        return DiscoveryResult((), None, 0)

    for name in examples.RUNS:
        monkeypatch.setattr(examples, name, lambda name=name: run(name))
    examples.main()
    assert names == [
        "treloar",
        "fiber_composit",
        "reinforced_membran",
        "asics_foam",
        "soft_beam",
    ]
    examples.main("soft_elastometer")
    assert names[-1] == "soft_elastometer"


def test_cancelled_preset_stops_the_remaining_batch(monkeypatch):
    cancelled = DiscoveryResult((), None, 0, cancelled=True)
    monkeypatch.setattr(examples, "treloar", lambda: cancelled)
    monkeypatch.setattr(
        examples, "fiber_composit", lambda: pytest.fail("Started a run after cancellation")
    )
    assert examples.main() == {"treloar": cancelled}
