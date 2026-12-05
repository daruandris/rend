# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Render a self-contained scientific HTML report from a separate template."""

from __future__ import annotations

from dataclasses import asdict, is_dataclass
from datetime import datetime
from html import escape
from pathlib import Path
from string import Template
from urllib.parse import quote

import numpy as np

from .console import collect_model_warnings


def _number(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return "—"
    return f"{value:.5g}" if np.isfinite(value) else "—"


def _status(ok, missing="Not run"):
    style, label = {
        True: ("pass", "Passed"),
        False: ("fail", "Failed"),
        None: ("unverified", missing),
    }[ok]
    return f'<span class="{style}">{label}</span>'


def _table(label, headings, rows):
    headers = "".join(f'<th scope="col">{heading}</th>' for heading in headings)
    return (
        f'<div class="table-scroll" role="region" aria-label="{label}" tabindex="0">'
        f"<table><thead><tr>{headers}</tr></thead><tbody>{''.join(rows)}</tbody></table></div>"
    )


_FE_NAMES = {
    "reaction": "Reaction force (loaded face)",
    "volume_mean_P": "Volume-averaged first Piola stress",
    "integrated_energy": "Integrated total FE energy",
    "newton_coarse": "Newton solve (coarse)",
    "newton_fine": "Newton solve (fine)",
}


def _render_fe_convergence(model):
    """Structured FE checks; preserve tri-state results without hiding failures."""
    payload = getattr(model, "fe_convergence_metrics", None) or {}
    comparison = payload.get("comparison", {})
    rows = []
    studies = (
        ("Mesh (4 → 6 nodes per axis, 10 increments)", comparison.get("mesh", {})),
        ("Load steps (5 → 10 increments, 6 nodes per axis)", comparison.get("increments", {})),
    )
    for heading, metrics in studies:
        for key, value in metrics.items():
            if not isinstance(value, dict) or "passed" not in value:
                continue
            passed = value["passed"]
            detail = [escape(str(value["detail"]))] if value.get("detail") else []
            if "normalized_change" in value:
                detail.append(
                    f"Normalized change {_number(value['normalized_change'])} (limit 1), "
                    f"Δ {_number(value.get('absolute_change'))} "
                    f"(limit {_number(value.get('allowed_change'))})"
                )
            if key.startswith("newton_"):
                detail.append(
                    f"Max iterations {_number(value.get('max_iterations'))}, "
                    f"max residual {_number(value.get('max_final_residual'))}"
                )
            rows.append(
                f'<tr><td>{heading}</td><th scope="row">{escape(_FE_NAMES.get(key, key))}</th>'
                f'<td class="check-result">{_status(passed, "Unverified")}</td>'
                f"<td>{'<br>'.join(detail)}</td></tr>"
            )
    if not rows:
        return ""
    hint = (
        '<p class="subtle">Total energy includes the near-incompressible volumetric term.</p>'
        if payload.get("formulation") == "near_incompressible_regularized_total"
        else ""
    )
    table = _table("FEM convergence", ("Study", "Metric", "Result", "Evidence"), rows)
    return (
        "<details><summary>FEM convergence</summary>"
        f'<div class="disclosure-body">{hint}{table}</div></details>'
    )


_DOMAIN_LABELS = {
    "finite_energy": "Finite energy",
    "finite_stress": "Finite nominal stress",
    "finite_tangent": "Finite tangent",
    "stress_covariance": "Stress covariance",
    "frame_indifference": "Frame indifference",
    "material_symmetry": "Material symmetry",
    "sampled_strong_ellipticity": "Strong ellipticity",
}


def _domain_number(value):
    """Keep sub-bracket resolution visible (general report numbers use 5 sig. figs.)."""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return "—"
    return f"{value:.10g}" if np.isfinite(value) else "—"


def _mode_name(mode):
    return escape(mode.replace("_", " ").capitalize())


def _interval(bounds):
    return "–".join(_domain_number(value) for value in bounds) if bounds is not None else "—"


def _render_validity_domain(model):
    """Show common sampled applicability first, per-check limits on expansion."""
    info = getattr(model, "validity_domain", None)
    if not info or not info.get("paths"):
        return (
            '<div class="applicability-static summary-line"><h3>Sampled applicability</h3>'
            '<span class="subtle">Unavailable</span></div>'
        )

    axis_labels = {"gamma": "γ", "lambda": "λ", "J": "J"}
    summary, rows = [], []
    for mode, path in info["paths"].items():
        axis = escape(axis_labels.get(path["axis"], path["axis"]))
        loading = _mode_name(mode)
        original = path.get("original_interval")
        common = path.get("applicable_interval")
        result = (
            f'<span class="applicable-range">{axis} {_interval(common)}</span>'
            if common is not None
            else '<span class="caution">No common interval</span>'
        )
        if common is not None and original is not None and path.get("covers_original") is False:
            result += ' <span class="caution">Partial coverage</span>'
        summary.append(f'<span class="applicability-path"><span>{loading}</span> {result}</span>')

        for check, sides in path.get("checks", {}).items():
            passing = path.get("sampled_passing_intervals", {}).get(check)
            directional = []
            for direction in ("lower", "upper"):
                value = sides.get(direction, {})
                status = value.get("status")
                bracket = value.get("first_failure_bracket")
                if bracket is not None:
                    left, right = sorted((float(bracket[0]), float(bracket[1])))
                    evidence = f"Failure bracket [{_domain_number(left)}, {_domain_number(right)}]"
                elif status == "no_failure_sampled":
                    evidence = "Passed through " + _domain_number(value.get("last_passing"))
                elif value.get("first_failing") is not None:
                    evidence = "First failure at " + _domain_number(value["first_failing"])
                else:
                    evidence = "Unverified"
                if status != "no_failure_sampled" and value.get("reason"):
                    evidence += " · " + str(value["reason"])
                directional.append(
                    f'<span class="evidence"><strong>{direction.title()}</strong> '
                    f"{escape(evidence)}</span>"
                )
            rows.append(
                f'<tr><td>{loading} ({axis})</td><th scope="row">'
                f"{escape(_DOMAIN_LABELS.get(check, check))}</th>"
                f'<td class="interval">{_interval(original)}</td>'
                f'<td class="interval">{_interval(passing)}</td>'
                f"<td>{''.join(directional)}</td></tr>"
            )

    if not rows:
        return (
            '<div class="applicability-static"><h3>Sampled applicability</h3>'
            f'<div class="applicability-summary">{" ".join(summary)}</div></div>'
        )
    table = _table(
        "Applicability by check",
        ("Loading", "Check", "Configured", "Passing", "Limits"),
        rows,
    )
    return (
        "<details><summary>Sampled applicability "
        f'<span class="applicability-summary">{" ".join(summary)}</span></summary>'
        f'<div class="disclosure-body">{table}</div></details>'
    )


_CONSTITUTIVE_NAMES = {
    "stress": "Stress",
    "tangent": "Tangent",
    "objectivity": "Frame indifference",
    "stress_covariance": "Stress covariance",
    "material_symmetry": "Material symmetry",
    "reference": "Reference state",
    "domain": "Energy domain",
}


def _render_checks(model, config, warnings):
    # Mandatory Rust admission is implicit for all returned candidates.
    search_checks = (
        ("Sampled strong ellipticity", "check_strong_ellipticity"),
        ("Reference tangent PSD", "check_reference_stability"),
    )
    checks = [
        ("Search", label, True if config.get(key) else None, "") for label, key in search_checks
    ]
    checks.append(("Float64", "Float64 audit", model.audit_status, model.audit_reason))
    for key, item in getattr(model, "constitutive_checks", {}).items():
        checks.append(("Constitutive", _CONSTITUTIVE_NAMES.get(key, key), item.passed, item.detail))
    fe_checks = (
        ("kinematic", "FEM kinematics"),
        ("robustness", "FEM robustness"),
        ("benchmark", "Affine patch benchmark"),
        ("convergence", "Free-DOF convergence"),
    )
    for key, label in fe_checks:
        checks.append(
            (
                "FEM",
                label,
                getattr(model, f"fe_{key}_status", None),
                getattr(model, f"fe_{key}_reason", ""),
            )
        )

    comparison = (getattr(model, "fe_convergence_metrics", None) or {}).get("comparison", {})
    failed = sum(ok is False for _, _, ok, _ in checks)
    if failed:
        summary = f'<span class="summary-status fail">{failed} failed</span>'
    elif comparison and getattr(model, "fe_convergence_status", None) is None:
        summary = '<span class="summary-status caution">Partial convergence check</span>'
    else:
        passed = sum(ok is True for _, _, ok, _ in checks)
        summary = f'<span class="summary-status pass">{passed} passed</span>' if passed else ""

    rows = []
    for stage, label, ok, reason in checks:
        reason = str(reason or "")
        missing = "Unverified" if stage == "Float64" or reason else "Not run"
        if reason == "Disabled by configuration":
            missing, reason = "Not run", ""
        if label == "Free-DOF convergence" and comparison:
            missing = "Partially verified"
        rows.append(
            f'<tr><th scope="row">{escape(label)}</th>'
            f'<td class="check-result">{_status(ok, missing)}</td>'
            f"<td>{stage}</td><td>{escape(reason)}</td></tr>"
        )
    table = _table("Validation checks", ("Check", "Result", "Stage", "Evidence"), rows)
    diagnostics = ""
    if warnings:
        items = "".join(f"<li>{escape(message)}</li>" for message in warnings)
        diagnostics = (
            "<details><summary>Numerical diagnostics</summary>"
            f'<div class="disclosure-body"><ul class="diagnostics">{items}</ul></div></details>'
        )
    return (
        '<details class="validation"><summary><span class="summary-line"><span>Validation</span> '
        f'{summary}</span></summary><div class="disclosure-body">'
        f"{table}{_render_fe_convergence(model)}{diagnostics}</div></details>"
    )


def _render_fit(index, scores, picture, active_modes):
    rows = []
    for mode, value in scores.get("modes", {}).items():
        rows.append(
            f'<tr><th scope="row">{_mode_name(mode)}</th><td>All tags</td>'
            f'<td class="numeric">{_number(value)}</td></tr>'
        )
        for tag, score in scores.get("tags", {}).get(mode, {}).items():
            rows.append(
                f'<tr><td></td><th scope="row">{escape(tag)}</th>'
                f'<td class="numeric">{_number(score)}</td></tr>'
            )
    breakdown = ""
    if rows:
        table = _table("R² breakdown", ("Loading mode", "Tag", "Unweighted R²"), rows)
        breakdown = (
            "<details><summary>R² by loading mode and tag</summary>"
            f'<div class="disclosure-body">{table}</div></details>'
        )
    plot = '<p class="subtle">Fit plot unavailable.</p>'
    if picture:
        attributes = (
            'class="plot plot--multi" tabindex="0" aria-label="Fit plot"'
            if len(active_modes) > 1
            else 'class="plot"'
        )
        plot = (
            f'<figure {attributes}><img loading="lazy" decoding="async" '
            f'alt="Measured and predicted responses for model {index}" '
            f'src="data:image/png;base64,{escape(picture)}"></figure>'
        )
        if {"uniaxial_volumetric", "biaxial_volumetric"}.intersection(active_modes):
            plot += (
                '<p class="subtle">Inferred pressure assumes zero traction in unmeasured lateral directions. '
                "Curves follow the loading order.</p>"
            )
    return f'<div class="fit"><h3>Experimental fit</h3>{plot}{breakdown}</div>'


def _render_exports(model):
    items = []
    for label, path_attribute, detail_attribute in (
        ("Material JSON", "json_path", "json_error"),
        ("Abaqus UHYPER", "solver_path", "solver_compile_detail"),
        ("UHYPER material-point check", None, "solver_numerical_detail"),
        ("Abaqus input deck", "abaqus_deck_path", None),
        ("Abaqus reference results", "abaqus_manifest_path", None),
        ("CalculiX ABAQUSNL UMAT", "calculix_umat_path", "calculix_export_detail"),
    ):
        path = getattr(model, path_attribute, None) if path_attribute else None
        detail = getattr(model, detail_attribute, None) if detail_attribute else None
        if not (path or detail):
            continue
        value = ""
        if path:
            file_name = Path(path).name
            value = f'<a href="{quote(file_name, safe="")}">{escape(file_name)}</a>'
        if detail:
            value += f'<div class="subtle">{escape(str(detail))}</div>'
        items.append(f"<li><strong>{label}</strong><div>{value}</div></li>")
    if not items:
        return ""
    return (
        '<details><summary>Exports</summary><div class="disclosure-body">'
        f'<ul class="exports">{"".join(items)}</ul></div></details>'
    )


def _render_run_settings(config, unit):
    items = [("Stress unit", unit)]
    if directions := config.get("fiber_directions"):
        vectors = " · ".join("(" + ", ".join(_number(v) for v in axis) + ")" for axis in directions)
        items.append(("Material directions", vectors))
    if weighting := config.get("_weighting_summary"):
        weights = "".join(
            f'<span class="setting-line">{escape(line)}</span>' for line in weighting.split("; ")
        )
        items.append(("Weighting", weights))
    if ranges := config.get("validation_ranges"):
        intervals = "".join(
            f'<span class="setting-line">{_mode_name(mode)} '
            f"{_interval((bounds['min'], bounds['max']))}</span>"
            for mode, bounds in ranges.items()
        )
        items.append(("Rust screening ranges", intervals))
    entries = "".join(f"<div><dt>{label}</dt><dd>{value}</dd></div>" for label, value in items)
    return (
        '<details><summary>Run settings</summary><div class="disclosure-body">'
        f'<dl class="settings">{entries}</dl></div></details>'
    )


def _duration(elapsed):
    if elapsed < 60:
        return f"{elapsed:.2f} s"
    minutes, seconds = divmod(round(elapsed), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours} h {minutes:02} min" if hours else f"{minutes} min {seconds:02} s"


def write_report(
    *, name, profile, config, elapsed, models, plotter, output_dir, rejected_models=()
):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    unit = escape(config["stress_unit"])
    cards = []
    for index, model in enumerate(sorted(models, key=lambda m: m.mse), 1):
        numerical_warnings = getattr(model, "numerical_warnings", [])
        try:
            with collect_model_warnings(numerical_warnings):
                scores = plotter.compute_r2_scores(model)
        except Exception:
            scores = {}
        try:
            with collect_model_warnings(numerical_warnings):
                picture = plotter.get_single_model_plot_base64(model)
        except Exception:
            picture = ""
        latex = escape(str(model.latex or model.as_latex))
        mse_unit = f' <span class="metric-unit">{unit}²</span>'
        cards.append(f"""<section class="model" aria-labelledby="model-{index}">
        <header class="model-header">
          <h2 id="model-{index}">Model {index}</h2>
          <dl class="metrics">
            <div><dt>Weighted MSE</dt><dd>{_number(model.mse)}{mse_unit}</dd></div>
            <div><dt>Unweighted R²</dt><dd>{_number(scores.get("global"))}</dd></div>
            <div><dt>Complexity</dt><dd>{escape(str(model.complexity))}</dd></div>
          </dl>
        </header>
        <div class="math" role="region" aria-label="Strain-energy equation" tabindex="0">\\[{latex}\\]</div>
        {_render_checks(model, config, numerical_warnings)}
        {_render_fit(index, scores, picture, getattr(plotter, "active_modes", ()))}
        {_render_validity_domain(model)}
        {_render_exports(model)}
        </section>""")
    if rejected_models:
        rejected_rows = [
            "<tr><td>"
            + str(int(entry.get("complexity", 0)))
            + "</td><td>"
            + _number(entry.get("clear_mse"))
            + "</td>"
            "<td><code>"
            + escape(str(entry.get("equation", "")))
            + "</code></td><td>"
            + escape(str(entry.get("reason", "")))
            + "</td></tr>"
            for entry in rejected_models
        ]
        table = _table(
            "Rejected candidates",
            ("Complexity", f"Weighted MSE ({unit}²)", "Equation", "Reason"),
            rejected_rows,
        )
        cards.append(
            '<section class="model rejections"><details><summary>'
            f"<h2>Rust final-stage rejections ({len(rejected_models)})</h2></summary>"
            f'<div class="disclosure-body">{table}</div></details></section>'
        )
    if not models:
        cards.insert(0, '<p class="empty">No models passed the final Rust screening.</p>')
    template = Template(
        (Path(__file__).parent / "templates" / "report.html").read_text(encoding="utf-8")
    )
    generated = datetime.now()
    html = template.substitute(
        title=escape(name),
        profile=_mode_name(profile.value),
        generations=f"{config['generations']:,}",
        elapsed=_duration(elapsed),
        count=len(models),
        run_settings=_render_run_settings(config, unit),
        models="\n".join(cards),
        generated=generated.isoformat(timespec="seconds"),
        generated_label=generated.strftime("%Y-%m-%d %H:%M"),
    )
    path = output_dir / "result.html"
    path.write_text(html, encoding="utf-8")
    return path


def _slug(name):
    import re

    return re.sub(r"[^a-zA-Z0-9_-]+", "_", name).strip("_")[:64] or "unnamed"


def create_run_directory(name: str, base: Path = Path("results")) -> Path:
    """Return a unique results folder shared by HTML and optional solver exports."""
    path = (base / f"{_slug(name)}_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}").resolve()
    path.mkdir(parents=True, exist_ok=False)
    return path
