# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Small, independently runnable 3D finite-element test using COMPILED Rend Fortran W.

This is a research verification harness, NOT Abaqus, Ansys, or CalculiX.
Eight-node displacement-based hexahedra with 2x2x2 Gauss quadrature, and
numerical energy minimization with free internal DOFs. It can expose interface
errors in the generated compiled energy code; it is not a qualified FE solver.
"""

from __future__ import annotations

import argparse
from contextlib import ExitStack
import ctypes
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np
from scipy.optimize import minimize


class FortranEnergy:
    """Compiled Fortran energy backend loaded through an explicit bind(C) ABI."""

    def __init__(self, source, *, compiler="gfortran"):
        self.compiler = shutil.which(compiler)
        if self.compiler is None:
            raise FileNotFoundError(f"{compiler} unavailable")
        self.source = Path(source).resolve()
        if not self.source.is_file():
            raise FileNotFoundError(self.source)

    def __enter__(self):
        with ExitStack() as resources:
            root = Path(resources.enter_context(tempfile.TemporaryDirectory(prefix="rend_fe_")))
            target = self._compile(root)
            if os.name == "nt":
                from _ctypes import FreeLibrary

                with os.add_dll_directory(str(Path(self.compiler).resolve().parent)):
                    library = ctypes.CDLL(str(target))
                # Windows locks the loaded DLL until its handle is released.
                resources.callback(FreeLibrary, library._handle)
            else:
                library = ctypes.CDLL(str(target))
            call = library.rend_energy_c
            call.argtypes = (
                np.ctypeslib.ndpointer(dtype=np.float64, flags="F_CONTIGUOUS"),
                ctypes.POINTER(ctypes.c_double),
            )
            call.restype = None
            self.lib = library
            self.call = call
            self._resources = resources.pop_all()
        return self

    def _compile(self, root):
        wrapper = root / "cbridge.f90"
        wrapper.write_text("""module rend_bridge
use, intrinsic :: iso_c_binding, only: c_double
use rend_material_kernel, only: rend_w
implicit none
contains
subroutine rend_energy_c(data, value) bind(C, name="rend_energy_c")
real(c_double), intent(in) :: data(9)
real(c_double), intent(out) :: value
real(c_double) :: f(3,3)
f = reshape(data, [3,3])
value = rend_w(f)
end subroutine rend_energy_c
end module rend_bridge
""")
        target = root / ("rend_energy.dll" if os.name == "nt" else "rend_energy.so")
        result = subprocess.run(
            [
                self.compiler,
                "-shared",
                "-fPIC",
                "-O2",
                str(self.source),
                str(wrapper),
                "-o",
                str(target),
            ],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=50,
        )
        if result.returncode:
            raise RuntimeError("Fortran shared-kernel compile failed: " + result.stderr[-1200:])
        return target

    def __exit__(self, *_):
        self.call = None
        self.lib = None
        self._resources.close()

    def __call__(self, f):
        f = np.array(f, dtype=np.float64, order="F")
        if f.shape != (3, 3) or np.linalg.det(f) <= 0:
            return float("inf")
        out = ctypes.c_double()
        self.call(f.ravel(order="F"), ctypes.byref(out))
        return float(out.value) if np.isfinite(out.value) else float("inf")


_S = np.array(
    [
        [-1, -1, -1],
        [1, -1, -1],
        [1, 1, -1],
        [-1, 1, -1],
        [-1, -1, 1],
        [1, -1, 1],
        [1, 1, 1],
        [-1, 1, 1],
    ],
    dtype=float,
)


def _mesh(n):
    if n < 1 or n > 7:
        raise ValueError("Mesh subdivisions n must be 1..7")
    nodes = np.array(
        [(i / n, j / n, k / n) for k in range(n + 1) for j in range(n + 1) for i in range(n + 1)],
        dtype=float,
    )

    def idx(i, j, k):
        return i + (n + 1) * (j + (n + 1) * k)

    elements = []
    for k in range(n):
        for j in range(n):
            for i in range(n):
                elements.append(
                    [
                        idx(i, j, k),
                        idx(i + 1, j, k),
                        idx(i + 1, j + 1, k),
                        idx(i, j + 1, k),
                        idx(i, j, k + 1),
                        idx(i + 1, j, k + 1),
                        idx(i + 1, j + 1, k + 1),
                        idx(i, j + 1, k + 1),
                    ]
                )
    return nodes, np.asarray(elements, dtype=int)


def _element_quadrature(x):
    ret = []
    h = 1 / np.sqrt(3.0)
    for xi in (-h, h):
        for eta in (-h, h):
            for zeta in (-h, h):
                xyz = np.array([xi, eta, zeta])
                dshape = np.empty((8, 3))
                for a in range(3):
                    others = [q for q in range(3) if q != a]
                    dshape[:, a] = (
                        _S[:, a]
                        / 8
                        * (1 + _S[:, others[0]] * xyz[others[0]])
                        * (1 + _S[:, others[1]] * xyz[others[1]])
                    )
                jac = x.T @ dshape
                det = float(np.linalg.det(jac))
                if det <= 0:
                    raise ArithmeticError("Reference element inverted")
                ret.append((dshape @ np.linalg.inv(jac), det))
    return ret


def _fixed_nodes(x, *, case, amplitude):
    fixed = {}
    for i, (xx, yy, zz) in enumerate(x):
        if case == "shear":
            if np.isclose(yy, 0):
                for j in range(3):
                    fixed[3 * i + j] = 0.0
            if np.isclose(yy, 1):
                fixed[3 * i] = amplitude
        else:
            if np.isclose(xx, 0):
                for j in range(3):
                    fixed[3 * i + j] = 0.0
            if np.isclose(xx, 1):
                if case == "bending":
                    fixed[3 * i] = -amplitude * (yy - 0.5)
                    fixed[3 * i + 1] = amplitude / 2
                    fixed[3 * i + 2] = 0.0
                elif case in ("uniaxial", "compression"):
                    fixed[3 * i] = amplitude if case == "uniaxial" else -abs(amplitude)
                else:
                    raise ValueError(f"Unsupported native FE case: {case}")
    return fixed


def run_case(energy, *, case="uniaxial", amplitude=0.06, n=1, bulk_regularization=0.0, maxiter=140):
    """Solve free-DOF equilibrium by minimizing compiled Fortran potential."""
    if not np.isfinite(amplitude) or abs(amplitude) > 0.3:
        raise ValueError("Small verification deformation required, |amplitude|<=0.3")
    if bulk_regularization < 0 or not np.isfinite(bulk_regularization):
        raise ValueError("Invalid optional bulk penalty")
    x, elements = _mesh(n)
    quad = [_element_quadrature(x[e]) for e in elements]
    fixed = _fixed_nodes(x, case=case, amplitude=amplitude)
    free = np.array(sorted(set(range(3 * len(x))) - set(fixed)), dtype=int)
    disp0 = np.zeros(3 * len(x))
    for i, value in fixed.items():
        disp0[i] = value
    ref = energy(np.eye(3))
    calls = [0]

    def potential(u):
        calls[0] += 1
        all_u = disp0.copy()
        all_u[free] = u
        unodes = all_u.reshape(-1, 3)
        total = 0.0
        for elem, qpts in zip(elements, quad):
            local = unodes[elem]
            for grad, weight in qpts:
                f = np.eye(3) + local.T @ grad
                J = np.linalg.det(f)
                if J <= 0:
                    return 1.0e12 + 1.0e10 * (1 - J) ** 2
                w = energy(f) - ref + 0.5 * bulk_regularization * (J - 1) ** 2
                if not np.isfinite(w):
                    return 1.0e12
                total += weight * w
        return float(total)

    if len(free):
        result = minimize(
            potential,
            np.zeros(len(free)),
            method="L-BFGS-B",
            options={"maxiter": maxiter, "ftol": 1e-12, "gtol": 2e-7, "maxls": 35},
        )
        solution = np.asarray(result.x)
        iterations = int(result.nit)
        grad_norm = float(np.linalg.norm(np.asarray(result.jac)))
        converged = bool(result.success or grad_norm < 1e-5)
        solver_message = str(result.message)
    else:
        solution = np.empty(0)
        iterations = 0
        grad_norm = 0.0
        converged = True
        solver_message = "All DOFs prescribed; no equilibrium unknowns"
    u = disp0.copy()
    u[free] = solution
    final_energy = potential(solution)
    return {
        "case": case,
        "amplitude": float(amplitude),
        "mesh_elements": int(len(elements)),
        "free_dofs": int(len(free)),
        "energy": float(final_energy),
        "converged": converged,
        "optimizer_iterations": iterations,
        "free_gradient_norm": grad_norm,
        "energy_evaluations": calls[0],
        "solver_message": solver_message,
        "max_displacement": float(np.max(np.abs(u))),
        "bulk_regularization": float(bulk_regularization),
        "warning": "Uses a basic total-displacement hex solver and numerically estimated derivatives; not commercial-solver qualification",
    }


def run_mesh_study(
    source,
    *,
    case="uniaxial",
    amplitude=0.06,
    meshes=(1, 2),
    bulk_regularization=0.0,
    compiler="gfortran",
):
    with FortranEnergy(source, compiler=compiler) as energy:
        runs = [
            run_case(
                energy, case=case, amplitude=amplitude, n=n, bulk_regularization=bulk_regularization
            )
            for n in meshes
        ]
    if len(runs) > 1:
        a, b = runs[-2]["energy"], runs[-1]["energy"]
        relative_change = abs(a - b) / (1e-10 + max(abs(a), abs(b)))
    else:
        relative_change = None
    return {
        "solver": "Rend internal educational 3D FE harness",
        "compiled_fortran_used": True,
        "solver_vendor_qualified": False,
        "case": case,
        "results": runs,
        "last_mesh_energy_relative_change": relative_change,
        "note": "Two-mesh sensitivity is not an asymptotic convergence proof.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fortran_energy_source")
    parser.add_argument(
        "--case", choices=["uniaxial", "compression", "shear", "bending"], default="uniaxial"
    )
    parser.add_argument("--amplitude", type=float, default=0.06)
    parser.add_argument("--mesh", type=int, nargs="+", default=[1, 2])
    parser.add_argument("--bulk-regularization", type=float, default=0.0)
    parser.add_argument("--output-json", type=Path, default=None)
    args = parser.parse_args()
    summary = run_mesh_study(
        args.fortran_energy_source,
        case=args.case,
        amplitude=args.amplitude,
        meshes=tuple(args.mesh),
        bulk_regularization=args.bulk_regularization,
    )
    text = json.dumps(summary, indent=2, allow_nan=False)
    if args.output_json:
        args.output_json.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
