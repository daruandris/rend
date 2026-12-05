# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Minimal, solver-neutral symbolic material interchange."""

from __future__ import annotations

import json
from pathlib import Path

import sympy as sp

SCHEMA = "rend.material.v4"


def _tree(expr):
    if isinstance(expr, sp.Number):
        return {"kind": "constant", "value": str(expr)}
    if isinstance(expr, sp.Symbol):
        return {"kind": "symbol", "name": str(expr)}
    if isinstance(expr, sp.Basic):
        return {
            "kind": "operation",
            "operator": expr.func.__name__,
            "args": [_tree(arg) for arg in expr.args],
        }
    raise TypeError("Cannot serialize unknown expression operand")


def package_material(
    model, *, profile, material_directions=(), stress_unit="MPa", original_ranges=None
):
    if getattr(model, "_sympy_expr", None) is None:
        raise ValueError("Cannot export a model without a parsed symbolic expression")
    profile = profile.value if hasattr(profile, "value") else str(profile)
    unit = stress_unit.value if hasattr(stress_unit, "value") else str(stress_unit)
    checks = {"float64": getattr(model, "audit_status", None)}
    for key, item in getattr(model, "constitutive_checks", {}).items():
        checks[key] = item.passed if hasattr(item, "passed") else item.get("passed")
    for key in ("kinematic", "robustness", "benchmark", "convergence"):
        checks["fe_" + key] = getattr(model, "fe_" + key + "_status", None)
    ranges = {
        mode: [float(span["min"]) ** 3, float(span["max"]) ** 3]
        if mode == "volumetric"
        else [float(span["min"]), float(span["max"])]
        for mode, span in (original_ranges or {}).items()
    }
    extended = {
        mode: path["applicable_interval"] if path.get("covers_original") else False
        for mode, path in (getattr(model, "validity_domain", None) or {}).get("paths", {}).items()
        if path.get("original_interval") is not None
    }
    base = {"rust": ranges} if ranges else {}
    base.update(
        {
            key: ranges if value else False
            for key, value in checks.items()
            if value is not None and (ranges or value is False)
        }
    )
    return {
        "schema": SCHEMA,
        "profile": profile,
        "unit": unit,
        "material_directions": [[float(x) for x in v] for v in material_directions],
        "expr": _tree(model._sympy_expr),
        "validation": {
            "base": base,
            "extended": extended,
        },
    }


def write_material_json(model, destination, **kwargs):
    return _write_material_document(package_material(model, **kwargs), destination)


def _write_material_document(document, destination):
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(document, indent=2, ensure_ascii=False, allow_nan=False),
        encoding="utf-8",
    )
    return target
