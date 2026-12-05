# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Conservative all-profile Fortran material-point verification kernel.

This is a standalone energy evaluation library, NOT Abaqus/CalculiX UMAT. It
expands supported printed SymPy expressions to scalar 3x3 formulas and checks
numerically against the independently executed Python material function.
Unsupported operators and missing material directions are rejected, not guessed.
No Rust AD oracle is implied by any passing result.
"""

from __future__ import annotations

from pathlib import Path
from itertools import product
import shutil
import subprocess
import tempfile

import numpy as np
import sympy as sp
from sympy.printing.fortran import fcode

from .solver_integration import _FORTRAN_OUTPUT_LICENSE, UnsupportedMaterialExport


def _scalarize(model, fibers=()):
    """Return scalar symbolic W(F_ij) and its nine Fortran-ready variables.

    Conversion reflects the public Python evaluator's numerical conventions;
    comparison with the original Rust executable remains a separate check.
    """
    root = getattr(model, "_sympy_expr", None)
    if root is None:
        raise UnsupportedMaterialExport("Unparseable model")
    symbols = [sp.Symbol(f"f{i + 1}{j + 1}", real=True) for i, j in product(range(3), repeat=2)]
    F = sp.Matrix(3, 3, symbols)
    directions = {}
    for idx, direction in enumerate(fibers, 1):
        arr = np.asarray(direction, dtype=float)
        if arr.shape != (3,) or not np.isfinite(arr).all():
            raise UnsupportedMaterialExport("Invalid three-component fiber direction")
        directions[f"X{idx}_Vec3"] = sp.Matrix([sp.Float(float(v), 17) for v in arr])
    I = sp.eye(3)

    def mat(x):
        if not isinstance(x, sp.MatrixBase) or x.shape != (3, 3):
            raise UnsupportedMaterialExport("Expected a 3x3 tensor")
        return x

    def vec(x):
        if not isinstance(x, sp.MatrixBase) or x.shape != (3, 1):
            raise UnsupportedMaterialExport("Expected a 3-vector")
        return x

    def dot(a, b):
        if isinstance(a, sp.MatrixBase) and isinstance(b, sp.MatrixBase):
            out = a.T * b if a.shape == b.shape == (3, 1) else a * b
            return out[0, 0] if out.shape == (1, 1) else out
        return a * b

    def det(x):
        return mat(x).det(method="domain-ge")

    def scalar(expr):
        if isinstance(expr, sp.Symbol):
            if str(expr) == "X0_Mat3":
                return F
            if str(expr) == "Identity_Mat3":
                return I
            if str(expr) in directions:
                return directions[str(expr)]
            raise UnsupportedMaterialExport(f"Unknown free symbol {expr}")
        if expr.is_Number:
            return expr
        name = expr.func.__name__
        if name == "Add":
            values = [scalar(v) for v in expr.args]
            try:
                return sum(values[1:], values[0])
            except (TypeError, ValueError) as exc:
                raise UnsupportedMaterialExport("Unsupported matrix addition") from exc
        if name == "Mul":
            values = [scalar(v) for v in expr.args]
            out = sp.Integer(1)
            for v in values:
                out = out * v
            return out
        if name == "Pow":
            return scalar(expr.args[0]) ** scalar(expr.args[1])
        if name in ("exp", "log", "sqrt", "sin", "cos", "tanh"):
            return getattr(sp, name)(scalar(expr.args[0]))
        a = [scalar(v) for v in expr.args]
        if name == "C_tensor":
            return mat(a[0]).T * a[0]
        if name == "B_tensor":
            return mat(a[0]) * a[0].T
        if name == "Trans_tensor":
            return mat(a[0]).T
        if name == "Cof_tensor":
            return det(a[0]) * mat(a[0]).inv().T
        if name == "Inv_func":
            return mat(a[0]).inv()
        if name == "E_tensor":
            return (mat(a[0]).T * a[0] - I) / 2
        if name == "dev_func":
            return mat(a[0]) - sp.trace(a[0]) / 3 * I
        if name in ("tr_func", "I1_func"):
            return sp.trace(mat(a[0]))
        if name == "I2_func":
            t = sp.trace(mat(a[0]))
            return (t * t - sp.trace(a[0] * a[0])) / 2
        if name == "J_func":
            # Public Python parser's J(C)=sqrt(det C). Robust for SPD C.
            return sp.sqrt(det(a[0]))
        if name in ("I1_bar_func", "I2_bar_func"):
            C = mat(a[0]).T * a[0]
            J = det(a[0])
            if name == "I1_bar_func":
                return sp.trace(C) * (J + sp.Float("1e-15")) ** (-sp.Rational(2, 3))
            return (
                (sp.trace(C) ** 2 - sp.trace(C * C))
                / 2
                * (J + sp.Float("1e-15")) ** (-sp.Rational(4, 3))
            )
        if name in ("J2_func", "J3_func"):
            d = mat(a[0]) - sp.trace(a[0]) / 3 * I
            return sp.trace(d * d) / 2 if name == "J2_func" else det(d)
        if name == "Dot_func":
            return dot(a[0], a[1])
        if name == "Vec3_func":
            return sp.Matrix(a)
        if name in (
            "I4_func",
            "I5_func",
            "I6_func",
            "I7_func",
            "I4_active_func",
            "I4_star_func",
            "I5_star_func",
            "I8_func",
            "I80_func",
        ):
            if name == "I80_func":
                aa, bb = vec(a[0]), vec(a[1])
                return (aa.dot(bb)) / sp.sqrt(
                    (aa.dot(aa) + sp.Float("1e-15")) * (bb.dot(bb) + sp.Float("1e-15"))
                )
            C = mat(a[0])
            aa = vec(a[1])
            aa2 = aa.dot(aa) + sp.Float("1e-15")
            q4 = (aa.T * C * aa)[0] / aa2
            q5 = (C * aa).dot(C * aa) / aa2
            if name in ("I4_func", "I6_func"):
                return q4
            if name in ("I5_func", "I7_func"):
                return q5
            if name == "I8_func":
                bb = vec(a[2])
                bb2 = bb.dot(bb) + sp.Float("1e-15")
                ab = sp.sqrt(aa2 * bb2)
                i8 = (aa.T * C * bb)[0] / ab
                return i8
            x = q4 - 1
            delta = sp.Float("0.02")
            t = sp.Min(sp.Max(x / delta, sp.Float("0.0")), sp.Float("1.0"))
            act4 = 1 + delta * (t**3 - t**4 / 2) + sp.Max(x - delta, sp.Float("0.0"))
            if name == "I4_active_func":
                return act4
            if len(a) < 3:
                raise UnsupportedMaterialExport("Dispersion parameter absent")
            kap = a[2]
            if name == "I4_star_func":
                return kap * sp.trace(C) + (1 - 3 * kap) * q4
            return kap * sp.trace(C * C) + (1 - 3 * kap) * q5
        if name in ("J7_func", "J8_func", "J9_func"):
            C = mat(a[0])
            vectors = [vec(v) for v in a[1:4]]
            if len(vectors) != 3:
                raise UnsupportedMaterialExport("Cubic operator expects three axes")
            cs = [(v.T * C * v)[0] for v in vectors]
            ds = [(C * v).dot(C * v) for v in vectors]
            if name == "J7_func":
                return sum(c * c for c in cs)
            if name == "J8_func":
                return sum(c**3 for c in cs)
            return sum(c * d for c, d in zip(cs, ds))
        if name == "softplus_func":
            x = a[0]
            y = a[1] if len(a) > 1 else sp.Integer(0)
            peak = sp.Max(20 * x, 20 * y)
            return (peak + sp.log(sp.exp(20 * x - peak) + sp.exp(20 * y - peak))) / 20
        raise UnsupportedMaterialExport(f"Unsupported expression operator: {name}")

    out = scalar(root)
    if isinstance(out, sp.MatrixBase) or not isinstance(out, sp.Expr):
        raise UnsupportedMaterialExport("Result is not a scalar energy")
    if out.free_symbols - set(symbols):
        raise UnsupportedMaterialExport("Unexpected symbolic variables remain")
    return out, symbols


def generate_fortran_material_point(model, *, fibers=()):
    """Produce portable Fortran 90 energy kernel for the supported AST subset."""
    expr, variables = _scalarize(model, fibers)
    # CSE keeps code small for nested invariant formulas. CSE replacements are
    # assigned sequentially, so downstream expressions use earlier variables.
    temporaries, reduced = sp.cse(expr, symbols=sp.numbered_symbols("tmp_"))
    lines = [
        *_FORTRAN_OUTPUT_LICENSE,
        "! Rend portable energy kernel: material-point VERIFICATION ONLY.",
        "! No UMAT/solver ABI and no claim of constitutive stability.",
        "module rend_material_kernel",
        "implicit none",
        "contains",
        "function rend_w(F) result(w)",
        "implicit none",
        "real(kind=8), intent(in) :: F(3,3)",
        "real(kind=8) :: w",
    ]
    if variables:
        lines.append("real(kind=8) :: " + ", ".join(map(str, variables)))
    if temporaries:
        for var, _ in temporaries:
            lines.append(f"real(kind=8) :: {var}")
    for i in range(3):
        for j in range(3):
            lines.append(f"{variables[3 * i + j]} = F({i + 1},{j + 1})")
    for var, value in temporaries:
        lines.extend(
            fcode(value, assign_to=str(var), source_format="free", standard=95).splitlines()
        )
    lines.extend(fcode(reduced[0], assign_to="w", source_format="free", standard=95).splitlines())
    lines.extend(["end function rend_w", "end module rend_material_kernel", ""])
    return "\n".join(lines)


def write_fortran_material_point(model, destination, *, fibers=()):
    target = Path(destination)
    source = generate_fortran_material_point(model, fibers=fibers)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(source, encoding="utf-8")
    return target


def verify_fortran_material_point(model, source, *, fibers=(), compiler="gfortran", states=None):
    """Compile + execute actual energy kernel and compare to Python on physical F.

    Reports None if no Python reference/compiler is available; this test does
    NOT validate Rust VM energy. Its 'passed' result is Python/Fortran only.
    """
    compiler = shutil.which(compiler)
    if compiler is None:
        return None, "Fortran compiler not installed"
    try:
        reference = model.get_numpy_function()
    except (AttributeError, ImportError) as exc:
        return None, f"Python reference unavailable: {exc}"
    if reference is None:
        return None, "Python reference unavailable"
    # The compiler is run in a temporary working directory. The source may
    # have been exported to a relative 'results\model_....f90' path on Windows.
    # Resolve it before changing cwd (and use native Windows path separators).
    source = Path(source).expanduser().resolve()
    if not source.is_file():
        return False, f"Fortran source file not found: {source}"
    Fs = (
        list(states)
        if states is not None
        else [
            np.eye(3),
            np.diag([1.2, 0.95, 1.03]),
            np.array([[1.08, 0.11, 0.02], [0, 1.0, 0.05], [0, 0, 0.94]]),
        ]
    )
    if any(np.asarray(f).shape != (3, 3) or np.linalg.det(f) <= 0 for f in Fs):
        return False, "Invalid non-positive-J test state"
    lines = [
        "program rend_test",
        "use rend_material_kernel",
        "implicit none",
        "real(kind=8) :: F(3,3)",
    ]
    for f in Fs:
        for i, j in product(range(3), repeat=2):
            lines.append(f"F({i + 1},{j + 1}) = {float(f[i, j]):.17e}".replace("e", "d"))
        lines.append("print *, rend_w(F)")
    lines.append("end program rend_test")
    with tempfile.TemporaryDirectory(prefix="rend_point_") as tmp:
        path = Path(tmp)
        driver = path / "driver.f90"
        driver.write_text("\n".join(lines) + "\n")
        exe = path / ("rend_driver.exe" if __import__("os").name == "nt" else "rend_driver")
        try:
            result = subprocess.run(
                [
                    compiler,
                    "-O0",
                    "-g",
                    "-ffpe-trap=invalid,zero,overflow",
                    str(source),
                    str(driver),
                    "-o",
                    str(exe),
                ],
                capture_output=True,
                text=True,
                timeout=45,
                check=False,
                cwd=tmp,
            )
            if result.returncode:
                return False, "Fortran compile/link failed: " + result.stderr[-1800:]
            result = subprocess.run(
                [str(exe)], capture_output=True, text=True, timeout=25, check=False
            )
            if result.returncode:
                return False, "Fortran runtime failure: " + result.stderr[-1000:]
            actual = np.fromstring(result.stdout.replace("D", "E"), sep=" ")
            if len(actual) != len(Fs):
                return False, f"Fortran returned {len(actual)} rather than {len(Fs)} energies"
            kwargs = {f"X{i}_Vec3": np.asarray(v, float) for i, v in enumerate(fibers, 1)}
            expected = np.array(
                [float(np.asarray(reference(X0_Mat3=f, **kwargs)).reshape(-1)[0]) for f in Fs]
            )
            if not (np.isfinite(actual).all() and np.isfinite(expected).all()):
                return False, "Nonfinite Python/Fortran energy"
            rel = np.abs(actual - expected) / (
                1e-8 + 1e-6 * np.maximum(np.abs(actual), np.abs(expected))
            )
            maximum = float(np.max(rel))
            return (
                maximum <= 1,
                f"Compiled Fortran vs Python W: {len(Fs)} states, max normalized error {maximum:.4g} (<=1 passes); NOT checked against Rust VM",
            )
        except (OSError, subprocess.TimeoutExpired, ValueError) as exc:
            return False, f"{type(exc).__name__}: {exc}"
