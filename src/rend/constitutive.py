# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Opt-in constitutive *numerical verification*, separate from Rust screening.

Three-valued results prevent numerical evidence from being mistaken for global
proof, a dimension audit or an Abaqus execution. No rejected model is removed.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from itertools import permutations, product
import numpy as np

from .f64_audit import _states


@dataclass(frozen=True)
class ConstitutiveChecks:
    """Optional independent post-search checks; all checks can be disabled separately.

    Error tolerances apply to the numerical comparisons below.
    The stress/tangent checks compare complex-step derivatives against numerical
    stencils where supported; they do NOT assert agreement with the Rust AD engine.
    """

    stress: bool = True
    tangent: bool = True
    objectivity: bool = True
    stress_covariance: bool = True
    material_symmetry: bool = True
    reference: bool = True
    domain: bool = True
    relative_tolerance: float = 0.02
    absolute_tolerance: float = 1e-5
    step: float = 2e-4
    max_states: int = 18

    def __post_init__(self):
        if any(
            type(getattr(self, name)) is not bool
            for name in (
                "stress",
                "tangent",
                "objectivity",
                "stress_covariance",
                "material_symmetry",
                "reference",
                "domain",
            )
        ):
            raise TypeError("Constitutive check switches must be bool")
        if not (
            0 < self.relative_tolerance < 1
            and 0 < self.absolute_tolerance < 1
            and 1e-7 <= self.step <= 1e-2
        ):
            raise ValueError("Invalid verification tolerances/step")
        if type(self.max_states) is not int or not 1 <= self.max_states <= 200:
            raise ValueError("max_states must be between 1 and 200")


@dataclass(frozen=True)
class CheckResult:
    passed: bool | None
    detail: str
    max_error: float | None = None
    samples: int = 0

    def to_dict(self):
        return asdict(self)


def _rotation(rng):
    a = rng.standard_normal((3, 3))
    q, r = np.linalg.qr(a)
    q = q @ np.diag(np.sign(np.diag(r)))
    if np.linalg.det(q) < 0:
        q[:, 0] *= -1
    return q


def _cubic_rotations(axes):
    a = np.array(axes, dtype=float).T
    for p in permutations(range(3)):
        for signs in product((-1, 1), repeat=3):
            q = np.eye(3)[:, p] * np.array(signs)
            if np.linalg.det(q) > 0:
                yield a @ q @ a.T


def _axial_half_turn(axis):
    """Proper pi rotation about a unit reference axis."""
    a = np.asarray(axis, dtype=float)
    a /= np.linalg.norm(a)
    return 2.0 * np.outer(a, a) - np.eye(3)


def _material_symmetry_rotations(profile, fibers):
    """Return only group elements warranted by the declared structural axes.

    For arbitrary orthotropy, a symmetry cannot be inferred from a name alone.
    Fiber invariants I4/I5 are even in each axis; dispersive I8 couples axes
    1 and 2 and is invariant only when their signs change together.
    """
    axes = [np.asarray(v, dtype=float) / np.linalg.norm(v) for v in fibers]
    if profile == "compressible_cubic" and len(axes) == 3:
        return list(_cubic_rotations(axes))
    if (
        profile not in ("incompressible_anisotropic", "incompressible_anisotropic_dispersive")
        or not axes
    ):
        return []
    if len(axes) == 1 or all(abs(np.dot(axes[0], a)) > 1 - 1e-8 for a in axes[1:]):
        a = axes[0]
        skew = np.array([[0.0, -a[2], a[1]], [a[2], 0.0, -a[0]], [-a[1], a[0], 0.0]])
        return [
            np.eye(3) + np.sin(t) * skew + (1 - np.cos(t)) * (skew @ skew)
            for t in (0.43, 1.13, np.pi)
        ]
    candidates = list(axes)
    candidates += [np.cross(x, y) for i, x in enumerate(axes) for y in axes[i + 1 :]]
    result = []
    for axis in candidates:
        if np.linalg.norm(axis) < 1e-8:
            continue
        rot = _axial_half_turn(axis)
        signs = []
        for a in axes:
            rotated = rot @ a
            sign = 1.0 if np.dot(rotated, a) > 0 else -1.0
            if np.linalg.norm(rotated - sign * a) > 1e-7:
                break
            signs.append(sign)
        else:
            if profile.endswith("dispersive") and len(signs) >= 2 and signs[0] != signs[1]:
                continue
            if not np.allclose(rot, np.eye(3)) and not any(
                np.allclose(rot, prev) for prev in result
            ):
                result.append(rot)
    return result


def _balanced_states(config, compressible, fibers, limit):
    """Round-robin across loading families instead of truncating early families."""
    from collections import defaultdict

    groups = defaultdict(list)
    for kind, f in _states(config, compressible, fibers):
        groups[kind].append((kind, f))
    chosen = groups.pop("identity", [])[:1]
    # Ensure every configured family gets a sample where budget permits.
    names = list(groups)
    offset = 0
    while len(chosen) < limit and names:
        name = names[offset % len(names)]
        chosen.append(groups[name].pop(0))
        if not groups[name]:
            names.remove(name)
            offset = 0
        else:
            offset += 1
    return chosen


class ConstitutiveVerifier:
    """Numerical material-point checks for all five Rend material profiles.

    The incompressible stress is the derivative of the supplied extension of W;
    hydrostatic pressure is not determined by W and is NOT checked here.
    """

    def __init__(self, config, *, profile, material_directions=(), stress_unit="MPa", checks=None):
        self.config = config
        self.profile = profile.value if hasattr(profile, "value") else str(profile)
        self.compressible = self.profile.startswith("compressible_")
        self.fibers = tuple(np.asarray(a, dtype=float) for a in material_directions)
        self.stress_unit = stress_unit.value if hasattr(stress_unit, "value") else stress_unit
        self.checks = checks or ConstitutiveChecks()
        self.rng = np.random.default_rng(202604)

    def verify(self, model):
        selected = self.checks
        names = (
            "stress",
            "tangent",
            "objectivity",
            "stress_covariance",
            "material_symmetry",
            "reference",
            "domain",
        )
        results = {k: CheckResult(None, "Disabled by configuration") for k in names}
        fun = model.get_numpy_function()
        if fun is None:
            return {
                k: CheckResult(False, "Unparseable symbolic energy") if getattr(selected, k) else v
                for k, v in results.items()
            }
        args = {f"X{i}_Vec3": a for i, a in enumerate(self.fibers, 1)}

        def w(f):
            f = np.asarray(f, dtype=np.float64)
            if np.linalg.det(f) <= 0:
                raise ValueError("nonpositive J")
            with np.errstate(all="raise"):
                out = np.asarray(fun(X0_Mat3=f, **args), dtype=np.float64)
            if out.size != 1 or not np.isfinite(out).all():
                raise ArithmeticError("energy is not a finite scalar")
            return float(out.reshape(-1)[0])

        h = selected.step

        def p_complex(f):
            # Complex-step differentiation supplies a mathematically independent
            # derivative stencil for holomorphic energy expressions.  Operators
            # such as real-valued max/abs may not support complex input; those
            # cases cannot be called independently verified here.
            tiny = 1e-25
            grad = np.empty((3, 3))
            for i in range(3):
                for j in range(3):
                    z = np.asarray(f, dtype=np.complex128).copy()
                    z[i, j] += 1j * tiny
                    with np.errstate(all="raise"):
                        out = np.asarray(fun(X0_Mat3=z, **args))
                    if out.size != 1 or not np.isfinite(out).all():
                        raise ArithmeticError("Complex-step energy is not a finite scalar")
                    grad[i, j] = float(np.imag(out.reshape(-1)[0]) / tiny)
            return grad

        def p2(f):
            grad = np.empty((3, 3))
            for i in range(3):
                for j in range(3):
                    d = np.zeros((3, 3))
                    d[i, j] = h
                    grad[i, j] = (w(f + d) - w(f - d)) / (2 * h)
            return grad

        def p4(f):
            grad = np.empty((3, 3))
            for i in range(3):
                for j in range(3):
                    d = np.zeros((3, 3))
                    d[i, j] = h
                    grad[i, j] = (-w(f + 2 * d) + 8 * w(f + d) - 8 * w(f - d) + w(f - 2 * d)) / (
                        12 * h
                    )
            return grad

        def compare(label, pairs, note=""):
            largest = 0.0
            count = 0
            try:
                for a, b in pairs:
                    a, b = np.asarray(a), np.asarray(b)
                    if not (np.isfinite(a).all() and np.isfinite(b).all()):
                        raise ArithmeticError("nonfinite values")
                    error = float(
                        np.max(
                            np.abs(a - b)
                            / (
                                selected.absolute_tolerance
                                + selected.relative_tolerance * np.maximum(np.abs(a), np.abs(b))
                            )
                        )
                    )
                    largest = max(largest, error)
                    count += 1
                return CheckResult(
                    largest <= 1.0,
                    f"{note} Normalized max error {largest:.4g}, tolerance <= 1.",
                    largest,
                    count,
                )
            except Exception as exc:
                return CheckResult(False, f"{label}: {type(exc).__name__}: {exc}", None, count)

        states = _balanced_states(self.config, self.compressible, self.fibers, selected.max_states)
        # Identity is always included, including when all validation ranges are disabled.
        if not states:
            states = [("identity", np.eye(3))]
        if selected.domain:
            try:
                for _, f in states:
                    _ = w(f)
                    _ = p4(f)
                results["domain"] = CheckResult(
                    True,
                    "Finite energy and numerical first derivatives on tested states",
                    samples=len(states),
                )
            except Exception as exc:
                results["domain"] = CheckResult(False, f"{type(exc).__name__}: {exc}")
        if selected.stress:
            try:
                pairs = [(p_complex(f), p4(f)) for _, f in states]
                results["stress"] = compare(
                    "stress",
                    pairs,
                    "Complex-step energy derivative vs 4-point finite-difference P.",
                )
            except Exception as exc:
                results["stress"] = CheckResult(
                    None,
                    f"Independent complex-step unavailable: {type(exc).__name__}: {exc}; no stress verification claim",
                )
        if selected.tangent:

            def tangent(f, scale, gradient):
                a = np.zeros((9, 9))
                for index in range(9):
                    d = np.zeros((3, 3))
                    d.flat[index] = h * scale
                    a[:, index] = ((gradient(f + d) - gradient(f - d)) / (2 * h * scale)).ravel()
                return a

            try:
                pairs = [
                    (tangent(f, 1, p_complex), tangent(f, 1, p4))
                    for _, f in states[: min(4, len(states))]
                ]
                results["tangent"] = compare(
                    "tangent",
                    pairs,
                    "Jacobian of complex-step P vs Jacobian of numerical 4-point P (not solver DDSDDE).",
                )
            except Exception as exc:
                results["tangent"] = CheckResult(
                    None,
                    f"Independent derivative comparison unavailable: {type(exc).__name__}: {exc}",
                )
        if selected.objectivity:
            rotations = [_rotation(self.rng) for _ in range(3)]
            results["objectivity"] = compare(
                "objectivity",
                ((w(q @ f), w(f)) for _, f in states for q in rotations),
                "W(QF)=W(F).",
            )
        if selected.stress_covariance:
            rotations = [_rotation(self.rng) for _ in range(2)]
            results["stress_covariance"] = compare(
                "covariance",
                ((p4(q @ f), q @ p4(f)) for _, f in states[:4] for q in rotations),
                "P(QF)=QP(F), using numerical material stress.",
            )
        if selected.material_symmetry:
            if self.profile in ("compressible_isotropic", "incompressible_isotropic"):
                rots = [_rotation(self.rng) for _ in range(4)]
                results["material_symmetry"] = compare(
                    "isotropic",
                    ((w(f @ r), w(f)) for _, f in states for r in rots),
                    "Right-rotation isotropy.",
                )
            elif self.profile == "compressible_cubic" and len(self.fibers) == 3:
                rots = list(_cubic_rotations(self.fibers))
                results["material_symmetry"] = compare(
                    "cubic",
                    ((w(f @ r), w(f)) for _, f in states[:5] for r in rots),
                    "24 proper cubic group transformations.",
                )
            else:
                rots = _material_symmetry_rotations(self.profile, self.fibers)
                if rots:
                    results["material_symmetry"] = compare(
                        "structural symmetry",
                        ((w(f @ r), w(f)) for _, f in states for r in rots),
                        f"{len(rots)} proper material-axis-preserving rotations; no unsupported general isotropy claim.",
                    )
                else:
                    results["material_symmetry"] = CheckResult(
                        None,
                        "No nontrivial material symmetry follows from the supplied axes; not verified",
                    )
        if selected.reference:
            try:
                f0 = np.eye(3)
                energy = abs(w(f0))
                p = p4(f0)
                residual = (
                    np.max(np.abs(p))
                    if self.compressible
                    else max(np.max(np.abs(p - np.diag(np.diag(p)))), np.ptp(np.diag(p)))
                )
                ok = energy <= selected.absolute_tolerance and residual <= (
                    selected.absolute_tolerance + selected.relative_tolerance
                )
                results["reference"] = CheckResult(
                    bool(ok),
                    f"|W(I)|={energy:.4g}, residual stress={residual:.4g}; incompressible pressure is undetermined",
                    float(max(energy, residual)),
                    1,
                )
            except Exception as exc:
                results["reference"] = CheckResult(False, str(exc))
        return results
