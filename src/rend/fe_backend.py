# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Self-contained permissively licensed 3-D finite-element validation backend.

Uses JAX (Apache-2.0) for consistent first/second energy derivatives and
NumPy/SciPy (BSD) for element assembly and sparse Newton equilibrium.
Eight-node hexahedra, 2x2x2 Gauss integration, total Lagrangian formulation.
For nearly incompressible materials the element-average J mixed energy is
obtained by static condensation of cellwise Jbar and p, matching the stationary
three-field potential. Not intended as a qualified production FE solver.
"""

from __future__ import annotations
from dataclasses import dataclass
import numpy as np
import jax
import jax.numpy as jnp
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from scipy.optimize import minimize

jax.config.update("jax_enable_x64", True)

_CORNERS = np.array(
    [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)],
    dtype=int,
)


def _element_quadrature(n):
    """Grad N (8 Gauss pts, 8 nodes, 3 dims) and dV on unit cube cells."""
    q = (0.5 - 0.5 / np.sqrt(3), 0.5 + 0.5 / np.sqrt(3))
    grads = []
    for x in q:
        for y in q:
            for z in q:
                grad = np.empty((8, 3))
                for a, (cx, cy, cz) in enumerate(_CORNERS):
                    grad[a] = (
                        (1 if cx else -1) * (y if cy else 1 - y) * (z if cz else 1 - z),
                        (x if cx else 1 - x) * (1 if cy else -1) * (z if cz else 1 - z),
                        (x if cx else 1 - x) * (y if cy else 1 - y) * (1 if cz else -1),
                    )
                grads.append(grad * (n - 1))
    return np.asarray(grads), np.full(8, (1 / (n - 1)) ** 3 / 8)


def cube(n):
    if n < 2:
        raise ValueError("At least two nodes per spatial axis required")
    points = np.asarray(
        [
            (i / (n - 1), j / (n - 1), k / (n - 1))
            for k in range(n)
            for j in range(n)
            for i in range(n)
        ],
        dtype=float,
    )
    cells = np.asarray(
        [
            [(k + z) * n * n + (j + y) * n + (i + x) for x, y, z in _CORNERS]
            for k in range(n - 1)
            for j in range(n - 1)
            for i in range(n - 1)
        ],
        dtype=int,
    )
    return points, cells


def _dirichlet(points, mode, move, *, clamp):
    """Displacement constraints with the same physical boundary conditions as the
    historical FEM checks: left-coordinate symmetry planes and, if requested,
    a rigid *driven* uniaxial face. All coordinates are within a unit cube.

    A symmetry plane x=0 only constrains u_x, not all displacements; similarly
    for y=0 and z=0. Pinning only three nodes instead was NOT equivalent.
    """
    ids = {}

    def fix(node, component, value):
        dof = 3 * int(node) + component
        if dof in ids and not np.isclose(ids[dof], value, atol=1e-12):
            raise ValueError(f"Conflicting boundary displacement at DOF {dof}")
        ids[dof] = float(value)

    if mode in ("uniaxial", "biaxial"):
        # Three symmetry planes at the origin (not fixed/gripped faces).
        for node, x in enumerate(points):
            for axis in range(3):
                if np.isclose(x[axis], 0.0):
                    fix(node, axis, 0.0)
        # The right loaded face is displaced in the corresponding normal axis.
        for node, x in enumerate(points):
            if np.isclose(x[0], 1.0):
                fix(node, 0, move)
                if mode == "uniaxial" and clamp:
                    # 'clamped=True' refers to the driven/right face, NOT the
                    # left symmetry face. This was reversed in the first port.
                    fix(node, 1, 0.0)
                    fix(node, 2, 0.0)
            if mode == "biaxial" and np.isclose(x[1], 1.0):
                fix(node, 1, move)
        if mode == "biaxial" and clamp:
            # Historical FE convergence sets clampes=(True, True) when falling
            # back to biaxial loading, but those two rigid faces intersect on
            # a unit cube. Do not silently invent a different BVP.
            raise ValueError("Two intersecting clamped biaxial faces are unsupported on a cube")
    elif mode == "shear":
        for node, x in enumerate(points):
            if np.isclose(x[1], 0.0):
                for axis in range(3):
                    fix(node, axis, 0.0)
            if np.isclose(x[1], 1.0):
                fix(node, 0, move)
                fix(node, 1, 0.0)
                fix(node, 2, 0.0)
            # Symmetry through thickness, as in the original loadcase.
            if np.isclose(x[2], 0.0):
                fix(node, 2, 0.0)
    else:
        raise ValueError(f"Unsupported FE loading: {mode}")
    dofs = np.asarray(sorted(ids), dtype=int)
    return dofs, np.asarray([ids[dof] for dof in dofs], dtype=float)


@dataclass
class SolveResult:
    points: np.ndarray
    cells: np.ndarray
    displacement: np.ndarray
    reaction: np.ndarray
    volume_mean_P: np.ndarray
    integrated_energy: float
    newton_iterations: list
    newton_final_residuals: list
    gradient: np.ndarray
    F: np.ndarray
    stress: np.ndarray
    recovery_iterations: list


class FEMMaterial:
    """Differentiable constitutive law and exact condensed element energy."""

    def __init__(self, model, *, compressible, bulk, fibers):
        if getattr(model, "model_type", None) != "W":
            raise ValueError("Only strain-energy W models are supported")
        fun = model.get_jax_function()
        if fun is None:
            raise ValueError("Symbolic equation cannot be evaluated")
        self.compressible = bool(compressible)
        self.bulk = float(bulk)
        self.fibers = {
            k: jnp.asarray(v, dtype=jnp.float64)
            for k, v in fibers.items()
            if k in {str(s) for s in model._free_symbols}
        }

        def energy(F):
            if not self.compressible:
                J = jnp.linalg.det(F)
                F = F * (J ** (-1 / 3))
            return jnp.sum(fun(X0_Mat3=F, **self.fibers))

        self.energy = jax.jit(energy)
        self.stress = jax.jit(jax.grad(energy))
        self.tangent = jax.jit(jax.hessian(energy))
        self._kernels = {}

    def kernels(self, n):
        if n in self._kernels:
            return self._kernels[n]
        deriv, weights = _element_quadrature(n)
        dN = jnp.asarray(deriv)
        dV = jnp.asarray(weights)

        def element_energy(u_flat):
            u = u_flat.reshape(8, 3)
            F = jnp.eye(3) + jnp.einsum("ai,qaj->qij", u, dN)
            base = jnp.sum(jax.vmap(self.energy)(F) * dV)
            if not self.compressible:
                cell_J = jnp.sum(jax.vmap(jnp.linalg.det)(F) * dV) / jnp.sum(dV)
                base = base + 0.5 * self.bulk * jnp.sum(dV) * (cell_J - 1) ** 2
            return base

        value_grad = jax.jit(jax.vmap(jax.value_and_grad(element_energy)))
        tangent = jax.jit(jax.vmap(jax.hessian(element_energy)))

        def diagnostics(u):
            F = np.eye(3) + np.einsum("ai,qaj->qij", u, deriv)
            if not np.isfinite(F).all() or np.any(np.linalg.det(F) <= 0):
                raise FloatingPointError("Invalid deformation determinant")
            stress = np.asarray(jax.vmap(self.stress)(jnp.asarray(F)))
            if not self.compressible:
                vol_J = np.sum(np.linalg.det(F) * weights) / np.sum(weights)
                stress = stress + self.bulk * (vol_J - 1) * np.linalg.det(F)[
                    :, None, None
                ] * np.linalg.inv(F).transpose(0, 2, 1)
            return F, stress

        self._kernels[n] = (value_grad, tangent, diagnostics, weights)
        return self._kernels[n]


def _assemble(material, n, cells, displacement, *, stiffness):
    ndof = 3 * len(displacement)
    ids = (3 * cells[:, :, None] + np.arange(3)).reshape(len(cells), 24)
    u = displacement[cells].reshape(len(cells), 24)
    value_grad, tangent, _, _ = material.kernels(n)
    energies, grads = value_grad(jnp.asarray(u))
    energies = np.asarray(energies)
    grads = np.asarray(grads)
    if not np.isfinite(energies).all() or not np.isfinite(grads).all():
        raise FloatingPointError("Nonfinite FE energy/gradient")
    total = np.zeros(ndof)
    np.add.at(total, ids.ravel(), grads.ravel())
    if not stiffness:
        return float(energies.sum()), total, None
    blocks = np.asarray(tangent(jnp.asarray(u)))
    if not np.isfinite(blocks).all():
        raise FloatingPointError("Nonfinite FE stiffness")
    rows = np.broadcast_to(ids[:, :, None], blocks.shape).ravel()
    cols = np.broadcast_to(ids[:, None, :], blocks.shape).ravel()
    K = coo_matrix((blocks.ravel(), (rows, cols)), shape=(ndof, ndof)).tocsr()
    return float(energies.sum()), total, K


def _energy_recovery(material, n, cells, start, free, *, dN, target_residual):
    """Minimize the SAME assembled energy if undamped Newton is unable to
    find the equilibrium. This is not a relaxed physics acceptance criterion:
    the recovered solution must still satisfy the original force residual.
    """
    template = start.copy()

    def objective(x):
        trial = template.copy()
        trial[free] = x
        F = np.eye(3) + np.einsum("eai,qaj->eqij", trial.reshape(-1, 3)[cells], dN)
        if not np.isfinite(F).all() or np.any(np.linalg.det(F) <= 0):
            # Barrier by rejected trial; no invalid deformations may pass.
            return 1.0e8 + 1.0e3 * float(np.dot(x - start[free], x - start[free])), 2.0e3 * (
                x - start[free]
            )
        try:
            E, r, _ = _assemble(material, n, cells, trial.reshape(-1, 3), stiffness=False)
            if np.isfinite(E) and np.isfinite(r).all():
                return E, r[free]
        except (FloatingPointError, ValueError, OverflowError):
            pass
        return 1.0e8 + 1.0e3 * float(np.dot(x - start[free], x - start[free])), 2.0e3 * (
            x - start[free]
        )

    optimum = minimize(
        objective,
        start[free],
        jac=True,
        method="L-BFGS-B",
        options={
            "maxiter": 900,
            "maxls": 40,
            "gtol": min(target_residual * 0.1, 1e-10),
            "ftol": 2e-15,
            "maxcor": 30,
        },
    )
    result = template.copy()
    result[free] = optimum.x
    _, residual, _ = _assemble(material, n, cells, result.reshape(-1, 3), stiffness=False)
    if not np.isfinite(residual).all():
        raise RuntimeError("Energy recovery produced a nonfinite FE residual")
    return result, float(np.linalg.norm(residual[free])), int(optimum.nit)


def solve(
    material,
    mode,
    move,
    *,
    n=2,
    increments=5,
    clamp=False,
    max_iterations=16,
    residual_tolerance=1.4901161193847656e-8,
):
    """FElupe-compatible load cases and undamped Newton with energy rescue.

    Unlike the earlier port, a finite full Newton step is not rejected for
    increasing the energy. If a difficult model defeats Newton, the SAME FE
    energy is minimized and the free-DOF force residual is independently
    checked. Recovery details are retained; no numerical failure becomes PASS.
    """
    if increments <= 0:
        raise ValueError("increments must be positive")
    points, cells = cube(n)
    u = np.zeros((len(points), 3), dtype=float)
    histories, residuals, recovery_history = [], [], []
    ndof = 3 * len(points)
    dN, _ = _element_quadrature(n)
    previous_amplitude = 0.0
    for step_index, amplitude in enumerate(np.linspace(move / increments, move, increments), 1):
        fixed, values = _dirichlet(points, mode, float(amplitude), clamp=clamp)
        free = np.setdiff1d(np.arange(ndof), fixed, assume_unique=True)
        flat = u.ravel().copy()
        if step_index == 1:
            # A kinematically admissible initial guess, NOT a new boundary
            # condition: avoids a sharp displacement jump at the moving face.
            guess = np.zeros_like(u)
            if mode == "uniaxial":
                guess[:, 0] = amplitude * points[:, 0]
                if not material.compressible:
                    transverse = (1.0 + amplitude) ** (-0.5) - 1.0
                    profile = (1.0 - points[:, 0]) if clamp else 1.0
                    guess[:, 1] = transverse * points[:, 1] * profile
                    guess[:, 2] = transverse * points[:, 2] * profile
            elif mode == "biaxial":
                guess[:, :2] = amplitude * points[:, :2]
                if not material.compressible:
                    guess[:, 2] = ((1.0 + amplitude) ** (-2.0) - 1.0) * points[:, 2]
            elif mode == "shear":
                guess[:, 0] = amplitude * points[:, 1]
            flat = guess.ravel().copy()
        elif previous_amplitude != 0.0:
            flat *= amplitude / previous_amplitude
        flat[fixed] = values
        initial = flat.copy()
        recovery = 0
        if not len(free):
            iterations, final_residual = 0, 0.0
        else:
            newton_failed = None
            for iteration in range(max_iterations + 1):
                try:
                    E, r, K = _assemble(material, n, cells, flat.reshape(-1, 3), stiffness=True)
                except (FloatingPointError, ValueError) as exc:
                    newton_failed = f"invalid FE evaluation: {exc}"
                    break
                final_residual = float(np.linalg.norm(r[free]))
                if final_residual < residual_tolerance:
                    break
                if iteration == max_iterations:
                    newton_failed = f"maximum Newton iterations ({max_iterations})"
                    break
                with np.errstate(divide="ignore", invalid="ignore"):
                    delta = spsolve(K[free, :][:, free], -r[free])
                if not np.isfinite(delta).all():
                    newton_failed = "singular or ill-conditioned tangent"
                    break
                accepted = False
                # Full Newton (as used in the old solver) is always tried first.
                # Only safeguard against J<=0/nonfinite states, not energy rise.
                for fraction in (
                    1.0,
                    0.5,
                    0.25,
                    0.125,
                    0.0625,
                    0.03125,
                    0.015625,
                    0.0078125,
                    0.00390625,
                ):
                    trial = flat.copy()
                    trial[free] += fraction * delta
                    trial_F = np.eye(3) + np.einsum(
                        "eai,qaj->eqij", trial.reshape(-1, 3)[cells], dN
                    )
                    if not np.isfinite(trial_F).all() or np.any(np.linalg.det(trial_F) <= 0):
                        continue
                    try:
                        trial_energy, trial_r, _ = _assemble(
                            material, n, cells, trial.reshape(-1, 3), stiffness=False
                        )
                        if np.isfinite(trial_energy) and np.isfinite(trial_r).all():
                            flat = trial
                            accepted = True
                            break
                    except (FloatingPointError, ValueError, OverflowError):
                        continue
                if not accepted:
                    newton_failed = "Newton trial left admissible J>0 domain"
                    break
            iterations = iteration
            if newton_failed is not None:
                # The physical BVP has not changed: only search for its
                # equilibrium by a safeguarded variational route.
                flat, final_residual, recovery = _energy_recovery(
                    material, n, cells, initial, free, dN=dN, target_residual=residual_tolerance
                )
                # Polish recovered iterate using undamped Newton; this is not
                # a tolerance relaxation or a different constitutive model.
                for polish in range(8):
                    if final_residual < residual_tolerance:
                        break
                    _, r, K = _assemble(material, n, cells, flat.reshape(-1, 3), stiffness=True)
                    with np.errstate(divide="ignore", invalid="ignore"):
                        delta = spsolve(K[free, :][:, free], -r[free])
                    if not np.isfinite(delta).all():
                        break
                    trial = flat.copy()
                    trial[free] += delta
                    trial_F = np.eye(3) + np.einsum(
                        "eai,qaj->eqij", trial.reshape(-1, 3)[cells], dN
                    )
                    if not np.isfinite(trial_F).all() or np.any(np.linalg.det(trial_F) <= 0):
                        break
                    flat = trial
                    _, r, _ = _assemble(material, n, cells, flat.reshape(-1, 3), stiffness=False)
                    final_residual = float(np.linalg.norm(r[free]))
                    iterations += 1
                if final_residual >= residual_tolerance or not np.isfinite(final_residual):
                    raise RuntimeError(
                        f"Unable to establish FE equilibrium at step {step_index}/{increments}: "
                        f"mode={mode}, move={amplitude:.6g}, mesh={n}; "
                        f"Newton: {newton_failed}; energy-recovery iterations={recovery}; "
                        f"final residual={final_residual:.3g}"
                    )
        histories.append(iterations)
        residuals.append(final_residual)
        recovery_history.append(recovery)
        u = flat.reshape(-1, 3)
        previous_amplitude = amplitude
    energy, internal, _ = _assemble(material, n, cells, u, stiffness=False)
    _, _, diagnostics, _ = material.kernels(n)
    ps, fs = [], []
    for nodes in cells:
        F, stress = diagnostics(u[nodes])
        fs.append(F)
        ps.append(stress)
    P = np.asarray(ps)
    F = np.asarray(fs)
    return SolveResult(
        points,
        cells,
        u,
        internal.reshape(-1, 3),
        np.mean(P, axis=(0, 1)),
        energy,
        histories,
        residuals,
        internal,
        F,
        P,
        recovery_history,
    )


def patch(material, F, n):
    """Assembled affine patch with all nodes prescribed and three face reactions."""
    xyz, cells = cube(n)
    u = xyz @ (np.asarray(F) - np.eye(3)).T
    E, r, _ = _assemble(material, n, cells, u, stiffness=False)
    _, _, diagnostics, _ = material.kernels(n)
    Fs = []
    Ps = []
    for ids in cells:
        f, p = diagnostics(u[ids])
        Fs.append(f)
        Ps.append(p)
    return xyz, np.asarray(Fs), np.asarray(Ps), r.reshape(-1, 3), E
