"""Single-file HTML generation, security escaping and validation tri-state."""

from copy import copy
from pathlib import Path
import time

import pytest

from rend.config import MaterialProfile
from rend.report import _slug, write_report, create_run_directory


class Plotter:
    def __init__(self, picture=""):
        self.picture = picture

    def compute_r2_scores(self, model):
        return {
            "global": 0.75,
            "modes": {"uniaxial": 0.83, "planar": 0.91},
            "tags": {"uniaxial": {"<malicious>": 0.72}, "planar": {"compression": 0.92}},
        }

    def get_single_model_plot_base64(self, model):
        return self.picture


def render(tmp_path, models, name="Sample", plotter=None, config=None):
    return write_report(
        name=name,
        profile=MaterialProfile.INCOMPRESSIBLE_ISOTROPIC,
        config={"generations": 100, "stress_unit": "kPa", **(config or {})},
        elapsed=1.5,
        models=models,
        plotter=plotter or Plotter(),
        output_dir=create_run_directory(name, tmp_path),
    )


def test_writes_template_based_report(tmp_path, fake_model):
    path = render(tmp_path, [fake_model])
    html = path.read_text(encoding="utf-8")
    assert path.name == "result.html"
    assert path.parent.parent == tmp_path
    assert "<html" in html
    assert "kPa" in html
    assert "<dt>Weighted MSE</dt>" in html and "kPa²" in html
    assert "<dt>Unweighted R²</dt><dd>0.75</dd>" in html
    assert '<th scope="row">Planar</th>' in html and "compression" in html
    assert "Float64 audit" in html
    assert "FEM kinematics" in html
    assert "FEM robustness" in html
    assert "Failed" in html and "Passed" in html


def test_not_run_does_not_display_failed(tmp_path, fake_model):
    fake_model.audit_status = None
    fake_model.fe_robustness_status = None
    html = render(tmp_path, [fake_model]).read_text(encoding="utf-8")
    assert '<span class="fail">Failed</span>' not in html
    # Mandatory Rust admission is implicit for returned equations and does not
    # clutter the HTML with redundant PASSED rows.
    assert "1 · Mandatory Rust" not in html
    assert "Final physical admission" not in html
    assert '<span class="unverified">Not run</span>' in html
    assert '<span class="unverified">Unverified</span>' in html


def test_all_pareto_equations_are_reported_even_if_failed(tmp_path, fake_model):
    failed = fake_model
    second = copy(fake_model)
    second.audit_status = False
    second.audit_reason = "broken audit"
    html = render(tmp_path, [failed, second]).read_text(encoding="utf-8")
    assert "Model 1" in html and "Model 2" in html
    assert "broken audit" in html


def test_html_escapes_untrusted_text(tmp_path, fake_model):
    fake_model.audit_reason = "<script>alert(1)</script>"
    fake_model.latex = "<img src=x onerror=alert(1)>"
    html = render(tmp_path, [fake_model], name="<b>bad</b>").read_text(encoding="utf-8")
    assert "<script>alert(1)</script>" not in html
    assert "<img src=x onerror" not in html
    assert "&lt;script&gt;" in html
    assert "&lt;malicious&gt;" in html
    assert "&lt;b&gt;bad&lt;/b&gt;" in html


def test_reports_do_not_overwrite_each_other(tmp_path):
    a = render(tmp_path, [])
    time.sleep(0.02)
    b = render(tmp_path, [])
    assert a != b
    assert a.exists() and b.exists()
    assert len(list(tmp_path.glob("*/result.html"))) == 2


@pytest.mark.parametrize(
    "name,expected",
    [
        ("name with spaces", "name_with_spaces"),
        ("../../traversal", "traversal"),
        ("", "unnamed"),
        ("éá!@#", "unnamed"),
    ],
)
def test_slug_sanitizes_filename(name, expected):
    assert _slug(name) == expected


def test_figure_failure_does_not_prevent_report(tmp_path, fake_model):
    class BrokenPlotter:
        def compute_r2_scores(self, model):
            raise ArithmeticError("undefined")

        def get_single_model_plot_base64(self, model):
            raise MemoryError("plot unavailable")

    html = render(tmp_path, [fake_model], plotter=BrokenPlotter()).read_text(encoding="utf-8")
    assert "Model 1" in html
    assert "Experimental fit" in html


def test_models_sorted_by_clear_mse_in_html(tmp_path, fake_model):
    worse = copy(fake_model)
    worse.mse = 1.5
    worse.latex = "W_{worse}"
    better = copy(fake_model)
    better.mse = 0.01
    better.latex = "W_{better}"
    html = render(tmp_path, [worse, better]).read_text(encoding="utf-8")
    assert html.index("W_{better}") < html.index("W_{worse}")
    assert html.index("Model 1") < html.index("W_{worse}")


def test_report_sections_are_nested_and_collapsed(tmp_path, fake_model):
    from html.parser import HTMLParser

    class Details(HTMLParser):
        def __init__(self):
            super().__init__()
            self.depth = 0
            self.summaries = []
            self.in_summary = False

        def handle_starttag(self, tag, attrs):
            if tag == "details":
                self.depth += 1
                assert "open" not in dict(attrs)
            if tag == "summary":
                self.in_summary = True
                self.summaries.append([self.depth, ""])

        def handle_endtag(self, tag):
            if tag == "summary":
                self.in_summary = False
            if tag == "details":
                self.depth -= 1

        def handle_data(self, data):
            if self.in_summary:
                self.summaries[-1][1] += data

    fake_model.fe_convergence_metrics = {
        "comparison": {
            "mesh": {"reaction": {"passed": True, "detail": "done"}},
            "increments": {"reaction": {"passed": True, "detail": "done"}},
        }
    }
    fake_model.validity_domain = {
        "paths": {
            "uniaxial": {
                "axis": "lambda",
                "original_interval": [0.8, 1.2],
                "applicable_interval": [0.5, 2.0],
                "covers_original": True,
                "sampled_passing_intervals": {"finite_energy": [0.5, 2.0]},
                "checks": {
                    "finite_energy": {
                        "lower": {"status": "no_failure_sampled", "last_passing": 0.5},
                        "upper": {"status": "no_failure_sampled", "last_passing": 2.0},
                    }
                },
            }
        }
    }
    html = render(tmp_path, [fake_model]).read_text(encoding="utf-8")
    parser = Details()
    parser.feed(html)
    assert parser.depth == 0
    assert parser.summaries == [
        [1, "Run settings"],
        [1, "Validation 1 failed"],
        [2, "FEM convergence"],
        [1, "R² by loading mode and tag"],
        [1, "Sampled applicability Uniaxial λ 0.5–2"],
    ]
    assert 'class="applicable-range">λ 0.5–2' in html
    assert "Configured" in html and "Passed through 0.5" in html
    assert "Partially verified" in html and "<h3>Experimental fit</h3>" in html


def test_applicability_summary_shows_shared_interval_and_failed_original(tmp_path, fake_model):
    fake_model.validity_domain = {
        "paths": {
            "uniaxial": {
                "axis": "lambda",
                "original_interval": [0.8, 1.5],
                "applicable_interval": [0.9, 1.3],
                "covers_original": False,
                "sampled_passing_intervals": {},
                "checks": {},
            }
        }
    }
    html = render(tmp_path, [fake_model]).read_text(encoding="utf-8")
    assert 'class="applicable-range">λ 0.9–1.3' in html
    assert '<span class="caution">Partial coverage</span>' in html


def test_run_settings_are_shown_once_and_exports_belong_to_their_model(tmp_path, fake_model):
    with_export = copy(fake_model)
    with_export.json_path = tmp_path / "model #1.json"
    with_export.calculix_export_detail = "Unsupported <operator>"
    html = render(
        tmp_path,
        [with_export, fake_model],
        config={
            "fiber_directions": [[1, 0, 0]],
            "validation_ranges": {"uniaxial": {"min": 0.8, "max": 1.2}},
            "_weighting_summary": "Endpoint weights: none; group weights: none",
        },
    ).read_text(encoding="utf-8")
    assert html.count("<dt>Material directions</dt>") == 1
    assert html.count("<dt>Weighting</dt>") == 1
    assert "Uniaxial 0.8–1.2" in html
    assert html.count("<summary>Exports</summary>") == 1
    assert '<a href="model%20%231.json">model #1.json</a>' in html
    assert "Unsupported &lt;operator&gt;" in html
