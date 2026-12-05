"""End-to-end Python orchestration with the Rust stream and FE solver isolated."""

import copy
import time
import re
import signal
import warnings

import numpy as np
import pytest

# Actual MaterialModel imports JAX, which is a required Rend runtime dependency.
pytest.importorskip("jax")

from rend.api import DiscoveryResult, MaterialRegressor, _interruption_signals
from rend.config import (
    DeformationRange,
    EdgeWeighting,
    GroupWeighting,
    MaterialProfile,
    Operator,
    SearchConfig,
    ValidationRanges,
)
from rend.f64_audit import Float64Auditor
from rend.regressor import SymbolicRegressor

ANSI_ESCAPE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")


def strip_ansi(text: str) -> str:
    """Remove ANSI escape sequences from captured console output."""
    return ANSI_ESCAPE.sub("", text)


class NoWindowPlotter:
    """GUI isolation: assertions concern orchestration rather than Matplotlib."""

    instances = []

    def __init__(self, *args, **kwargs):
        self.fig = None
        self.events = []
        type(self).instances.append(self)

    def pump_events(self):
        self.events.append("pump")

    def update_live(self, *args):
        self.events.append("update")
        self.fig = object()

    def finish_live(self, seconds):
        self.events.append(("finish", seconds))
        self.fig = None


@pytest.fixture(autouse=True)
def clear_fake_plotter_instances():
    NoWindowPlotter.instances.clear()


@pytest.fixture
def mocked_runner(monkeypatch, tmp_path):
    """Mock every non-Python numerical boundary, not config/CSV/weighting."""
    import rend.api as api
    import rend.plot

    monkeypatch.setattr(rend.plot, "MultiPlotter", NoWindowPlotter)
    monkeypatch.setattr(Float64Auditor, "check", lambda self, model, scale: (True, "ok"))

    received = []
    messages = [{"type": "final", "pareto_front": []}]

    def stream(self, rows, config):
        received.append((copy.deepcopy(rows), copy.deepcopy(config)))
        yield from messages

    monkeypatch.setattr(SymbolicRegressor, "fit_stream_solid", stream)

    def report(**kwargs):
        path = tmp_path / "report.html"
        path.write_text("<html>mock report</html>", encoding="utf-8")
        return path

    monkeypatch.setattr(api, "write_report", report)
    return messages, received


def test_default_run_successfully_serializes_rust_request(mocked_runner, api_kwargs, capsys):
    messages, received = mocked_runner
    runner = MaterialRegressor(**api_kwargs)
    result = runner.run()
    assert isinstance(result, DiscoveryResult)
    assert result.error is None and result.report_path.is_file()
    assert result.models == ()
    assert len(received) == 1
    rows, request = received[0]
    assert request["profile"] == "incompressible_isotropic"
    assert request["is_compressible"] is False
    assert request["validation_ranges"]["uniaxial"] == {"min": 0.85, "max": 1.3}
    assert "volumetric" in request["disabled_validation_modes"]
    assert len(rows) == 3
    assert all(row["weight"] == 1.0 for row in rows)
    assert "[info] Starting material discovery" in strip_ansi(capsys.readouterr().out)


def test_verbose_only_adds_generations_and_numerical_warnings_go_to_html(
    mocked_runner, api_kwargs, monkeypatch, tmp_path, capsys
):
    import rend.api as api
    from rend import report

    messages, _ = mocked_runner
    messages[:] = [
        {"type": "log", "msg": "Target MSE reached at generation 27."},
        {"type": "verbose", "g": 25, "mse": 0.01, "equation": "W = 0"},
        {"type": "stderr", "msg": "Rust diagnostic\nRust diagnostic"},
        {
            "type": "final",
            "pareto_front": [
                {"equation": "W = 0", "complexity": 1, "clear_mse": 0.1},
                {"equation": "W = 1", "complexity": 2, "clear_mse": 0.3},
            ],
        },
    ]

    def audit(self, model, scale):
        if model.mse == 0.1:
            for _ in range(2):
                warnings.warn("overflow encountered in dot", RuntimeWarning)
                warnings.warn("Review audit settings", UserWarning)
            return False, "nonfinite response"
        return True, "ok"

    def plot(self, model):
        if model.mse == 0.1:
            warnings.warn("overflow encountered in dot", RuntimeWarning)
            warnings.warn("invalid value encountered in matmul", RuntimeWarning)
            warnings.warn("invalid value encountered in subtract", RuntimeWarning)
        return ""

    monkeypatch.setattr(Float64Auditor, "check", audit)
    monkeypatch.setattr(NoWindowPlotter, "get_single_model_plot_base64", plot, raising=False)
    monkeypatch.setattr(api, "write_report", report.write_report)
    monkeypatch.setattr(report, "create_run_directory", lambda name: tmp_path)
    ordinary_messages = []
    for verbose in (False, True):
        result = MaterialRegressor(**api_kwargs, verbose=verbose).run()
        assert result.error is None
        captured = capsys.readouterr()
        output = strip_ansi(captured.out)
        assert ("[gen 0025]" in output) is verbose
        assert output.count("[warning] Rust diagnostic") == 1
        assert output.count("[warning] Review audit settings") == 1
        assert "[info] Target MSE reached" in output
        assert "[warning] Independent numerical checks failed for 1 of 2 equations" in output
        html = result.report_path.read_text(encoding="utf-8")
        for diagnostic in (
            "overflow encountered in dot",
            "invalid value encountered in matmul",
            "invalid value encountered in subtract",
        ):
            assert diagnostic not in output + captured.err
            assert html.count(diagnostic) == 1
        assert not result.models[1].numerical_warnings
        ordinary_messages.append(
            [
                line
                for line in output.splitlines()
                if line.startswith(("[info]", "[warning]")) and "Completed in" not in line
            ]
        )
    assert ordinary_messages[0] == ordinary_messages[1]


def test_advanced_settings_reach_rust_unchanged(mocked_runner, api_kwargs):
    messages, received = mocked_runner
    options = SearchConfig(
        subset_size=None,
        num_islands=2,
        island_size=64,
        mini_batch_size=16,
        add_operators=(Operator.SOFTPLUS,),
        exclude_operators=(Operator.ADD,),
    )
    result = MaterialRegressor.advanced(search=options, **api_kwargs).run()
    assert result.error is None
    cfg = received[0][1]
    assert cfg["use_full_dataset"] is True
    assert cfg["num_islands"] == 2
    assert cfg["add_operators"] == [Operator.SOFTPLUS.value]
    assert cfg["exclude_operators"] == [Operator.ADD.value]


@pytest.mark.parametrize(
    "argument,value",
    [
        ("max_generations", 0),
        ("max_generations", True),
        ("target_mse", 0),
        ("target_mse", np.nan),
        ("name", "  "),
        ("name", 12),
        ("search_checks", "invalid"),
        ("post_search_checks", True),
        ("profile", "incompressible_isotropic"),
        ("stress_unit", "MPa"),
        ("live_plot", "no"),
        ("validation_ranges", {}),
        ("material_directions", [[1, 2]]),
    ],
)
def test_invalid_constructor_inputs_fail_before_rust(api_kwargs, argument, value):
    args = dict(api_kwargs)
    args[argument] = value
    with pytest.raises((ValueError, TypeError)):
        MaterialRegressor(**args)


def test_invalid_strong_ellipticity_step():
    from rend import StrongEllipticityCheck

    with pytest.raises(ValueError, match="step"):
        StrongEllipticityCheck(step=0.2)


def test_unknown_tag_weight_is_rejected_without_launching_rust(mocked_runner, api_kwargs):
    _, received = mocked_runner
    runner = MaterialRegressor(
        **dict(api_kwargs, group_weighting=GroupWeighting(tag_weights={"not-in-file": 3}))
    )
    result = runner.run()
    assert result.report_path is None
    assert result.error and "Tag weights" in result.error
    assert received == []


def test_missing_csv_is_returned_as_error_and_never_launches_rust(
    mocked_runner, api_kwargs, tmp_path, capsys
):
    _, received = mocked_runner
    result = MaterialRegressor(**dict(api_kwargs, csv_path=tmp_path / "missing.csv")).run()
    assert result.models == () and result.report_path is None
    assert "FileNotFoundError" in result.error
    assert "[error] FileNotFoundError" in strip_ansi(capsys.readouterr().out)
    assert received == []


def test_rust_error_is_handled_as_result(mocked_runner, api_kwargs, monkeypatch, capsys):
    def broken(*args):
        raise RuntimeError("Rust exited with code 101")
        yield  # Keep this a generator.

    monkeypatch.setattr(SymbolicRegressor, "fit_stream_solid", broken)
    result = MaterialRegressor(**api_kwargs).run()
    assert "Rust exited with code 101" in result.error
    assert "[error] RuntimeError" in strip_ansi(capsys.readouterr().out)


def test_rust_malformed_event_is_a_controlled_error(mocked_runner, api_kwargs):
    messages, _ = mocked_runner
    messages[:] = [{"msg": "no type"}]
    result = MaterialRegressor(**api_kwargs).run()
    assert result.error is not None
    assert "KeyError" in result.error


def test_all_python_rejected_models_are_preserved_and_reported(
    mocked_runner, api_kwargs, monkeypatch
):
    messages, _ = mocked_runner
    messages[:] = [
        {
            "type": "final",
            "pareto_front": [
                {"equation": "W = 0", "complexity": 1, "clear_mse": 0.3},
                {"equation": "W = 1", "complexity": 2, "clear_mse": 0.1},
            ],
        }
    ]
    monkeypatch.setattr(
        Float64Auditor, "check", lambda self, model, scale: (False, "test rejection")
    )
    result = MaterialRegressor(**api_kwargs).run()
    assert result.error is None
    assert len(result.models) == 2
    assert all(m.audit_status is False for m in result.models)
    assert all(m.fe_kinematic_status is None for m in result.models)
    assert all(m.fe_robustness_status is None for m in result.models)


def test_live_plot_messages_and_finish_handled_in_gui_free_mock(
    mocked_runner, api_kwargs, monkeypatch
):
    messages, _ = mocked_runner
    messages[:] = [
        {"type": "live_plot", "g": 1, "mse": 1.0, "equation": "W = 0", "latex": "0"},
        {"type": "final", "pareto_front": []},
    ]
    result = MaterialRegressor(**dict(api_kwargs, live_plot=True)).run()
    assert result.error is None
    assert ("finish", 5) in NoWindowPlotter.instances[-1].events


@pytest.mark.parametrize("signum", [signal.SIGINT, signal.SIGTERM])
def test_signal_cancels_the_run_and_closes_the_live_plot(
    signum, mocked_runner, api_kwargs, monkeypatch, tmp_path, capsys
):
    monkeypatch.chdir(tmp_path)
    messages, _ = mocked_runner
    messages[:] = [{"type": "live_plot", "g": 1, "mse": 1.0, "equation": "W = 0"}]
    update = NoWindowPlotter.update_live

    def interrupt(plotter, *args):
        update(plotter, *args)
        signal.raise_signal(signum)

    monkeypatch.setattr(NoWindowPlotter, "update_live", interrupt)
    previous = signal.getsignal(signum)
    result = MaterialRegressor(**dict(api_kwargs, live_plot=True)).run()

    assert result.cancelled and result.error is None and result.report_path is None
    assert NoWindowPlotter.instances[-1].events[-2:] == ["update", ("finish", 0)]
    assert signal.getsignal(signum) is previous
    assert not (tmp_path / "results").exists()
    output = capsys.readouterr()
    assert "[error]" not in output.out and output.err == ""


def test_interrupted_report_drops_only_its_incomplete_run(
    mocked_runner, api_kwargs, monkeypatch, tmp_path
):
    monkeypatch.chdir(tmp_path)
    existing = tmp_path / "results" / "existing"
    existing.mkdir(parents=True)
    report = existing / "result.html"
    report.write_text("existing report", encoding="utf-8")

    def partial_report(output_dir, **kwargs):
        (output_dir / "result.html").write_text("partial report", encoding="utf-8")
        raise KeyboardInterrupt

    monkeypatch.setattr("rend.api.write_report", partial_report)
    result = MaterialRegressor(**api_kwargs).run()

    assert result.cancelled and result.report_path is None and result.error is None
    assert list(existing.parent.iterdir()) == [existing]
    assert report.read_text(encoding="utf-8") == "existing report"


def test_interrupt_is_raised_after_gui_callbacks_return():
    completed = []
    with _interruption_signals() as gui_events, pytest.raises(KeyboardInterrupt), gui_events():
        signal.raise_signal(signal.SIGINT)
        completed.append(True)
    assert completed == [True]


def test_weighted_rows_combines_mode_and_tag_settings(api_kwargs, rows):
    options = GroupWeighting(mode_weights={"uniaxial": 2}, tag_weights={"a": 4, ("shear", "fs"): 3})
    reg = MaterialRegressor(**dict(api_kwargs, group_weighting=options))
    weighted = reg._weighted_rows(rows)
    assert [row["weight"] for row in weighted] == [8, 8, 2, 2, 3, 3]


def test_balanced_weighting_equalizes_curves(api_kwargs, rows):
    reg = MaterialRegressor(**dict(api_kwargs, group_weighting=GroupWeighting(balance_tags=True)))
    weighted = reg._weighted_rows(rows)
    weights = np.asarray([r["weight"] for r in weighted])
    assert np.isfinite(weights).all()
    assert np.all(weights > 0)
    assert weights.mean() == pytest.approx(1.0)
    assert weights[0] > weights[2]  # tag a stress range =1, tag b range =4


def test_all_zero_group_weight_is_rejected(api_kwargs, rows):
    reg = MaterialRegressor(
        **dict(api_kwargs, group_weighting=GroupWeighting(mode_weights={"uniaxial": 0, "shear": 0}))
    )
    with pytest.raises(ValueError, match="no positive"):
        reg._weighted_rows(rows)


def test_empty_operator_set_is_rejected_in_constructor(api_kwargs):
    from rend.config import PRESET_OPERATORS

    operators = PRESET_OPERATORS[api_kwargs["profile"]]
    with pytest.raises(ValueError, match="empty"):
        MaterialRegressor.advanced(search=SearchConfig(exclude_operators=operators), **api_kwargs)


def test_public_api_has_no_binary_or_results_dir_or_float64_switch(api_kwargs):
    import inspect

    parameters = inspect.signature(MaterialRegressor).parameters
    for obsolete in ("binary_dir", "results_dir", "run_float64"):
        assert obsolete not in parameters
        with pytest.raises(TypeError, match="unexpected keyword"):
            MaterialRegressor(**dict(api_kwargs, **{obsolete: False}))


def test_report_and_optional_exports_share_run_folder(
    mocked_runner, api_kwargs, monkeypatch, tmp_path
):
    import rend.api as api
    from rend.report import write_report

    monkeypatch.chdir(tmp_path)
    folders = []
    monkeypatch.setattr(
        MaterialRegressor, "_export_materials", lambda self, models, folder: folders.append(folder)
    )
    monkeypatch.setattr(api, "write_report", write_report)
    result = MaterialRegressor(**api_kwargs).run()
    assert result.error is None
    assert result.report_path.name == "result.html"
    assert result.report_path.parent == folders[0]
    assert result.report_path.parent.parent == tmp_path / "results"


@pytest.mark.parametrize("planar", [None, DeformationRange(0.7, 1.3)])
def test_planar_rows_forwarded_without_enabling_probes(mocked_runner, api_kwargs, tmp_path, planar):
    _, received = mocked_runner
    csv = tmp_path / "planar.csv"
    csv.write_text("TestType,Tag,Stretch_1,Stress_1\nplanar,curve,0.8,-1\nshear,fs,0.2,0.1\n")
    options = dict(
        api_kwargs,
        csv_path=csv,
        group_weighting=GroupWeighting(
            mode_weights={"planar": 2.0}, tag_weights={("planar", "curve"): 3.0}
        ),
        validation_ranges=ValidationRanges(uniaxial=None, biaxial=None, planar=planar, shear=None),
    )
    assert MaterialRegressor(**options).run().error is None
    rows, request = received[0]
    assert rows == [
        {
            "test_type": "planar",
            "tag": "curve",
            "stretches": [0.8],
            "stresses": [-1.0],
            "weight": 6.0,
        },
        {"test_type": "shear", "tag": "fs", "stretches": [0.2], "stresses": [0.1], "weight": 1.0},
    ]
    assert ("planar" in request["disabled_validation_modes"]) == (planar is None)
    assert request["validation_ranges"].get("planar") == (
        None if planar is None else {"min": 0.7, "max": 1.3}
    )
    assert "shear_interpretation" not in request
    with pytest.raises(TypeError, match="shear_interpretation"):
        MaterialRegressor(**options, shear_interpretation="simple_shear")
