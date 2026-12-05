# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Parse the minimal solver-neutral Rend material AST with a fixed whitelist."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property
import json
from pathlib import Path
import re
import sys

import numpy as np
import sympy as sp

from .material_export import SCHEMA
from .solver_integration import UnsupportedMaterialExport


# Expression nodes are interpreted by a fixed, auditable whitelist.
_ALLOWED_FUNCS = frozenset(
    {
        "C_tensor",
        "B_tensor",
        "E_tensor",
        "Cof_tensor",
        "Trans_tensor",
        "I1_bar_func",
        "I2_bar_func",
        "I1_func",
        "I2_func",
        "J_func",
        "I4_func",
        "I5_func",
        "I6_func",
        "I7_func",
        "I4_active_func",
        "I8_func",
        "I80_func",
        "I4_star_func",
        "I5_star_func",
        "dev_func",
        "J2_func",
        "J3_func",
        "Inv_func",
        "Vec3_func",
        "Dot_func",
        "Cross_func",
        "J7_func",
        "J8_func",
        "J9_func",
        "softplus_func",
        "tr_func",
        "sin",
        "cos",
        "tanh",
        "exp",
        "log",
        "sqrt",
        "Max",
    }
)
_ALLOWED_VARS = {"X0_Mat3", "Identity_Mat3", "X1_Vec3", "X2_Vec3", "X3_Vec3"}
_NUM = re.compile(r"-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?(?:/\d+)?\Z")


def _parse_tree(tree, depth=0):
    if depth > 200 or not isinstance(tree, dict):
        raise UnsupportedMaterialExport("Invalid/deep expression tree")
    kind = tree.get("kind")
    if kind == "constant":
        value = tree.get("value")
        if not isinstance(value, str) or not _NUM.fullmatch(value):
            raise UnsupportedMaterialExport("Unsafe/non-numeric constant")
        if "/" in value:
            v = sp.Rational(value)
        elif "." in value or "e" in value.lower():
            v = sp.Float(value)
        else:
            v = sp.Integer(value)
        if not v.is_finite:
            raise UnsupportedMaterialExport("Non-finite constant")
        return v
    if kind == "symbol":
        name = tree.get("name")
        if name not in _ALLOWED_VARS:
            raise UnsupportedMaterialExport("Unknown symbol")
        return sp.Symbol(name, commutative=False if name == "X0_Mat3" else True)
    if kind != "operation":
        raise UnsupportedMaterialExport("Unknown expression node kind")
    op = tree.get("operator")
    rawargs = tree.get("args")
    if not isinstance(rawargs, list) or (op not in ("Add", "Mul") and len(rawargs) > 10):
        raise UnsupportedMaterialExport(f"Invalid arguments for operator {op}")
    args = [_parse_tree(x, depth + 1) for x in rawargs]
    if op == "Add":
        return sp.Add(*args, evaluate=False)
    if op == "Mul":
        return sp.Mul(*args, evaluate=False)
    if op == "Pow" and len(args) == 2:
        return sp.Pow(*args, evaluate=False)
    if op not in _ALLOWED_FUNCS:
        raise UnsupportedMaterialExport(f"Unknown function {op}")
    if op in ("sin", "cos", "tanh", "exp", "log", "sqrt") and len(args) == 1:
        return getattr(sp, op)(args[0], evaluate=False)
    if op == "Max" and args:
        return sp.Max(*args)
    return sp.Function(op)(*args)


@dataclass
class InterchangedMaterial:
    """Safe offline representation, not a Rust executable object."""

    _sympy_expr: sp.Expr
    profile: str
    material_directions: tuple[tuple[float, float, float], ...]
    unit: str

    @property
    def local_dict(self):
        # Names expected by UHYPER exporter.
        return {
            "X0_Mat3": sp.Symbol("X0_Mat3", commutative=False),
            "C": sp.Function("C_tensor"),
            "I1_bar": sp.Function("I1_bar_func"),
            "I2_bar": sp.Function("I2_bar_func"),
            "I1": sp.Function("I1_func"),
            "I2": sp.Function("I2_func"),
            "J": sp.Function("J_func"),
        }

    def get_numpy_function(self):
        return self._numpy_function

    @cached_property
    def _numpy_function(self):
        # Offline diagnostic: fully scalarize the whitelisted model with its
        # material directions, and create a pure NumPy reference evaluator.
        from .material_point_export import _scalarize

        expr, vars_ = _scalarize(self, self.material_directions)
        fn = sp.lambdify(vars_, expr, "numpy")

        def energy(**kwargs):
            f = np.asarray(kwargs["X0_Mat3"], dtype=float)
            if f.shape != (3, 3) or np.linalg.det(f) <= 0:
                raise ValueError("Physical F must be 3x3 with J>0")
            return float(fn(*f.ravel()))

        return energy


def load_material_json(path):
    """Validate schema/identity and decode without calling sympify/eval/parse_expr."""
    return _decode_material_document(json.loads(Path(path).read_text(encoding="utf-8")))


def _decode_material_document(content):
    if not isinstance(content, dict) or content.get("schema") != SCHEMA:
        raise UnsupportedMaterialExport("Unsupported JSON interchange schema")
    expr = _parse_tree(content.get("expr"))
    profile = content.get("profile")
    valid_profiles = {
        "incompressible_isotropic",
        "incompressible_anisotropic",
        "incompressible_anisotropic_dispersive",
        "compressible_isotropic",
        "compressible_cubic",
    }
    if profile not in valid_profiles:
        raise UnsupportedMaterialExport("Unknown material profile")
    directions = content.get("material_directions")
    if (
        not isinstance(directions, list)
        or len(directions) > 3
        or any(
            not isinstance(v, list)
            or len(v) != 3
            or any(type(x) not in (int, float) or not np.isfinite(x) for x in v)
            for v in directions
        )
    ):
        raise UnsupportedMaterialExport("Invalid or missing material_directions")
    if (
        "anisotropic" in profile
        and not directions
        or profile == "compressible_cubic"
        and len(directions) != 3
    ):
        raise UnsupportedMaterialExport("Required material orientations absent")
    unit = content.get("unit")
    if unit not in ("Pa", "kPa", "MPa"):
        raise UnsupportedMaterialExport("Unknown stress/energy unit")
    return InterchangedMaterial(expr, profile, tuple(tuple(v) for v in directions), unit)


def export_solver_from_json(path, directory, *, backend="standalone_fortran"):
    """Generate a supported backend from checked JSON; never claim solver execution."""
    return _export_solver(load_material_json(path), directory, backend)


def _export_solver(model, directory, backend):
    target = Path(directory)
    if backend == "standalone_fortran":
        from .material_point_export import write_fortran_material_point

        return write_fortran_material_point(
            model, target / "rend_energy.f90", fibers=model.material_directions
        )
    if backend == "abaqus_uhyper":
        from .solver_integration.uhyper import write_abaqus_uhyper
        from .solver_integration.uhyper.deck import write_uhyper_manual_deck

        source = write_abaqus_uhyper(model, target / "rend_uhyper.f90", profile=model.profile)
        write_uhyper_manual_deck(
            model, source, target / "rend_uhyper_patch.inp", profile=model.profile
        )
        return source
    if backend == "calculix_umat":
        from .solver_integration.calculix.abaqusnl import write_calculix_umat

        return write_calculix_umat(model, target / "rend_umat.f90", profile=model.profile)
    raise UnsupportedMaterialExport(f"Unsupported backend: {backend}")


def main(argv=None):
    """Generate a supported backend from a validated material AST."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("material_json", type=Path)
    parser.add_argument(
        "--backend",
        choices=["standalone_fortran", "abaqus_uhyper", "calculix_umat"],
        action="append",
        help="repeat to export several backends from the same material",
    )
    parser.add_argument("--output-dir", type=Path, default=Path("rend_export"))
    args = parser.parse_args(argv)
    try:
        material = load_material_json(args.material_json)
    except (UnsupportedMaterialExport, json.JSONDecodeError, OSError) as exc:
        parser.exit(1, f"{exc}\n")
    failed = False
    for backend in args.backend or ["standalone_fortran"]:
        try:
            print(_export_solver(material, args.output_dir, backend))
        except (UnsupportedMaterialExport, OSError) as exc:
            print(f"{backend}: {exc}", file=sys.stderr)
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
