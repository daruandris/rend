# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Free-DOF mesh and increment sensitivity diagnostics for GPL-free.

The mesh study uses equal load increments; the increment study uses the same
mesh.  The energy includes the condensed cell-wise mixed volumetric penalty, not only the strain-energy function supplied to the
solid.  A pass is a *sampled sensitivity check*, never a convergence proof.
"""

from __future__ import annotations

import numpy as np


OBSERVABLES = ("reaction", "volume_mean_P", "integrated_energy")


def _safe_float(value):
    try:
        result = float(value)
        return result if np.isfinite(result) else None
    except (TypeError, ValueError, OverflowError):
        return None


def mixed_internal_energy(
    isochoric_energy, *, bulk, reference_volumes, cell_jacobians, cell_pressures, deformed_volumes
):
    """Return the total *regularized mixed-formulation* internal potential.

    Implements the stationarity-equivalent three-field potential, cell by cell:

        E = int W_iso(F) dV + sum[ V*K*(Jbar-1)**2/2
                                   + p*(v-V*Jbar) ].

    V is initial cell volume, v the deformed cell volume, Jbar and p the
    stored dual variables.  An inconsistent solved state is a real numerical
    failure, not an unavailable check.
    """
    arrays = [
        np.asarray(x, dtype=float).ravel()
        for x in (reference_volumes, cell_jacobians, cell_pressures, deformed_volumes)
    ]
    V, Jbar, p, v = arrays
    if any(a.size == 0 for a in arrays) or len({a.size for a in arrays}) != 1:
        raise ValueError("FEM mixed cell fields have mismatched/empty shapes")
    if any(not np.isfinite(a).all() for a in arrays) or np.any(V <= 0):
        raise ArithmeticError("Invalid/nonfinite mixed cell volumes, Jacobians or pressure")
    if not np.isfinite(bulk) or bulk <= 0:
        raise ArithmeticError("Invalid FEM volumetric bulk modulus")
    # At converged equilibrium: Jbar=v/V, p=bulk*(Jbar-1).
    # These independent constitutive/constraint residuals detect incomplete
    # updates of the FEM internal mixed variables.
    jacobian_error = float(np.max(np.abs(v / V - Jbar)))
    pressure_error = float(np.max(np.abs(p - bulk * (Jbar - 1))))
    if jacobian_error > 1e-5:
        raise ArithmeticError(f"Mixed Jacobian constraint not satisfied: {jacobian_error:.6g}")
    if pressure_error > 1e-5 * max(1.0, float(bulk)):
        raise ArithmeticError(f"Mixed pressure constraint not satisfied: {pressure_error:.6g}")
    energy = float(
        isochoric_energy + np.sum(0.5 * bulk * V * (Jbar - 1.0) ** 2 + p * (v - V * Jbar))
    )
    if not np.isfinite(energy):
        raise ArithmeticError("Nonfinite total mixed energy")
    return energy


def evaluate_case(validator, material, model, *, mesh_n, increments, mode, move):
    """Independent free-DOF Newton solve and comparable FE observables."""
    from .fe_backend import solve

    result = solve(
        material, mode, move, n=mesh_n, increments=increments, clamp=(mode == "uniaxial")
    )
    xyz = result.points
    face = np.isclose(xyz[:, 0], xyz[:, 0].max())
    reaction = np.sum(result.reaction[face], axis=0)
    if not np.isfinite(reaction).all():
        raise ArithmeticError("Nonfinite FE reaction")
    return {
        "mesh_points_per_axis": mesh_n,
        "increments": increments,
        "reaction": reaction.tolist(),
        "volume_mean_P": result.volume_mean_P.tolist(),
        "integrated_energy": result.integrated_energy,
        "energy_kind": "full" if validator.is_compressible else "mixed_regularized",
        "energy_error": None,
        "energy_failure": False,
        "newton_iterations": result.newton_iterations,
        "equilibrium_recovery_iterations": result.recovery_iterations,
        "newton_final_residuals": result.newton_final_residuals,
        "case": mode,
        "end_displacement": move,
    }


def compare_convergence(a, b, *, relative_tolerance=0.05, absolute_tolerance=1e-5):
    """Compare *same-boundary-condition* runs on different mesh/step settings.

    The returned normalized error is divided by the allowed error.  PASS if
    <= 1.  Missing energy is UNVERIFIED; a nonfinite or inconsistent measured
    energy is FAILED, not silently passed.
    """
    outcomes = {}
    for name in OBSERVABLES:
        x, y = a.get(name), b.get(name)
        if name == "integrated_energy" and (
            "distortional_only" in (a.get("energy_kind"), b.get("energy_kind"))
        ):
            outcomes[name] = {
                "passed": None,
                "detail": "Distortional energy is not total FE energy",
            }
            continue
        if x is None or y is None:
            reason = (
                (a.get("energy_error") or b.get("energy_error"))
                if name == "integrated_energy"
                else None
            )
            failed = name == "integrated_energy" and (
                a.get("energy_failure") is True or b.get("energy_failure") is True
            )
            outcomes[name] = {
                "passed": False if failed else None,
                "detail": reason or "Not computed",
            }
            continue
        v, w = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
        if v.shape != w.shape or not np.isfinite(v).all() or not np.isfinite(w).all():
            outcomes[name] = {"passed": False, "detail": "Invalid/mismatched observable"}
            continue
        abs_change = float(np.linalg.norm(v - w))
        tolerance = float(
            absolute_tolerance + relative_tolerance * max(np.linalg.norm(v), np.linalg.norm(w))
        )
        normalized = abs_change / tolerance
        outcomes[name] = {
            "passed": bool(normalized <= 1),
            "normalized_change": normalized,
            "absolute_change": abs_change,
            "allowed_change": tolerance,
            "relative_tolerance": relative_tolerance,
            "detail": "Change <= tolerance" if normalized <= 1 else "Change exceeds tolerance",
        }
    for key, data in (("coarse", a), ("fine", b)):
        iterations = data.get("newton_iterations") or []
        residuals = data.get("newton_final_residuals") or []
        good = bool(
            iterations
            and residuals
            and len(iterations) == len(residuals)
            and all(np.isfinite(iterations))
            and all(np.isfinite(residuals))
            and all(i >= 0 for i in iterations)
            and max(residuals) < 1e-5
        )
        outcomes["newton_" + key] = {
            "passed": good,
            "max_iterations": max(iterations) if iterations else None,
            "max_final_residual": max(residuals) if residuals else None,
            "detail": "Final residual < 1e-5" if good else "Invalid/nonconverged Newton history",
        }
    statuses = [item["passed"] for item in outcomes.values()]
    return aggregate_status(statuses), outcomes


def aggregate_status(statuses):
    """Tri-state aggregate: FAIL dominates, otherwise unknown dominates PASS."""
    statuses = list(statuses)
    if any(value is False for value in statuses):
        return False
    if not statuses or any(value is None for value in statuses):
        return None
    return True


def compare_independent_studies(mesh_coarse, mesh_fine, step_coarse, step_fine, **kwargs):
    """Separate mesh refinement (same steps) from increment refinement (same mesh).

    `mesh_coarse` and `mesh_fine` have identical increments.  `step_coarse`
    and `step_fine` have identical meshes.  Each metric retains its own verdict.
    """
    if mesh_coarse["increments"] != mesh_fine["increments"]:
        raise ValueError("Mesh study must use equal increment counts")
    if step_coarse["mesh_points_per_axis"] != step_fine["mesh_points_per_axis"]:
        raise ValueError("Step study must use equal meshes")
    mesh_status, mesh = compare_convergence(mesh_coarse, mesh_fine, **kwargs)
    step_status, step = compare_convergence(step_coarse, step_fine, **kwargs)
    return aggregate_status((mesh_status, step_status)), {
        "mesh": mesh,
        "increments": step,
        "mesh_status": mesh_status,
        "increment_status": step_status,
        "tolerances": {
            "relative": kwargs.get("relative_tolerance", 0.05),
            "absolute": kwargs.get("absolute_tolerance", 1e-5),
        },
    }
