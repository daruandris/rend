# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Sampled post-discovery applicability map; never a proof of global validity.

Unlike the Rust screening ranges this scan *does not reject search candidates*.
It reports the last sampled passing state and a bracket for the first detected
failure on specified one-parameter deformation paths. No experimental target
stress, Rust VM, Fortran compiler, or FE solver is needed.
"""

from __future__ import annotations

import numpy as np

from .f64_audit import _rank_one, _material_frame
from .constitutive import _material_symmetry_rotations


# Fixed, deliberately extreme extrapolation envelopes (never auto-expanded).
# All axes are dimensionless: principal stretches lambda > 0, simple-shear
# engineering gamma (signed), and the *volume ratio J* for volumetric probes.
# These are finite numerical scan limits, NOT a guarantee of physical validity.
# No finite envelope can cover every possible future input; report coverage.
FIXED_RANGES = {
    "uniaxial": (1e-4, 1e4),
    "biaxial": (1e-4, 1e4),
    "planar": (1e-4, 1e4),
    "shear": (-1e3, 1e3),
    "volumetric": (1e-6, 1e6),  # J, not principal lambda; 0.01 <= J^(1/3) <= 100.
}
# Multi-decade windows need more than 7 samples per direction to avoid
# skipping orders of magnitude. Still only a sampled first-failure estimate.
POINTS = 13
BISECTIONS = 7
CURVATURE_STEP = 0.005
CURVATURE_TOLERANCE = 0.0201


def deformation(mode: str, x: float, compressible: bool, orientation: int = 0):
    """Representative path; orientation permutes axes for anisotropic samples."""
    f = np.eye(3)
    if mode == "uniaxial":
        v = (x, 1.0, 1.0) if compressible else (x, x**-0.5, x**-0.5)
        f = np.diag(np.roll(v, orientation))
    elif mode == "biaxial":
        v = (x, x, 1.0) if compressible else (x, x, x**-2.0)
        f = np.diag(np.roll(v, orientation))
    elif mode == "planar":
        f = np.diag(np.roll((x, 1.0, x**-1.0), orientation))
    elif mode == "shear":
        pairs = ((0, 1), (1, 0), (0, 2), (2, 0), (1, 2), (2, 1))
        i, j = pairs[orientation % len(pairs)]
        f[i, j] = x
    elif mode == "volumetric":
        # x is J, unlike the legacy Rust input range's principal lambda.
        f *= x ** (1.0 / 3.0)
    else:
        raise ValueError(f"Unsupported path: {mode}")
    return f


def _segments(low, high, anchor, mode, original=None):
    """Fixed scan bounds, dense near the identity, with original endpoints inside them."""

    def side(target):
        if mode == "shear":
            # Linear sampling over ±1000 would miss the entire small-strain
            # shear regime. Use a signed logarithmic magnitude from zero.
            magnitude = abs(float(target))
            if magnitude >= 1e-3:
                points = [0.0] + (
                    np.sign(target) * np.geomspace(1e-3, magnitude, POINTS - 1)
                ).tolist()
            else:
                points = np.linspace(0.0, target, POINTS).tolist()
        else:
            points = np.geomspace(anchor, target, POINTS).tolist()
        # The scan limits never change. Only ensure requested original bounds
        # inside the fixed scan are tested directly, not merely interpolated.
        if original is not None:
            points.extend(x for x in original if min(anchor, target) <= x <= max(anchor, target))
        return sorted(set(map(float, points)), reverse=(target < anchor))

    return {"lower": side(low), "upper": side(high)}


def _sample_check(func, F, fibers, *, compressible, kind, scale, profile):
    """One selected numerical property at a state; False means observed failure."""

    def w(A):
        with np.errstate(divide="raise", over="raise", invalid="raise", under="ignore"):
            q = np.asarray(func(X0_Mat3=A, **fibers))
        if q.size != 1 or not np.all(np.isfinite(q)) or np.iscomplexobj(q):
            raise ArithmeticError("energy is not a finite real scalar")
        return float(q.item()) / scale

    if np.linalg.det(F) <= 1e-10:
        return False, "J <= 1e-10"
    try:
        center = w(F)
        norm_scale = 1.0
        if kind == "finite_energy":
            return True, "finite real energy"
        if kind == "frame_indifference":
            angle = 0.49
            Q = np.array(
                [
                    [np.cos(angle), -np.sin(angle), 0.0],
                    [np.sin(angle), np.cos(angle), 0.0],
                    [0.0, 0.0, 1.0],
                ]
            )
            e = abs(w(Q @ F) - center)
            tol = 1e-6 * max(norm_scale, abs(center), 1.0)
            return e <= tol, f"|W(QF)-W(F)|={e:.4g}; tol={tol:.4g}"
        if kind == "material_symmetry":
            axes = [fibers[k] for k in sorted(fibers)]
            if profile in ("incompressible_isotropic", "compressible_isotropic"):
                angle = 0.73
                rotations = [
                    np.array(
                        [
                            [np.cos(angle), 0.0, np.sin(angle)],
                            [0.0, 1.0, 0.0],
                            [-np.sin(angle), 0.0, np.cos(angle)],
                        ]
                    )
                ]
            else:
                rotations = _material_symmetry_rotations(profile, axes)
            if not rotations:
                return None, "No justified nontrivial material symmetry for supplied axes"
            for rot in rotations:
                e = abs(w(F @ rot) - center)
                tol = 1e-6 * max(norm_scale, abs(center), 1.0)
                if e > tol:
                    return False, f"|W(FQ)-W(F)|={e:.4g}; tol={tol:.4g}"
            return True, f"{len(rotations)} material symmetry rotations checked"
        if kind == "finite_stress":
            # Finite real derivative: this is NOT independent Rust/AD agreement.
            h = CURVATURE_STEP * 0.2
            basis = np.eye(3)
            for i in range(3):
                for j in range(3):
                    H = np.outer(basis[i], basis[j])
                    val = (w(F + h * H) - w(F - h * H)) / (2 * h)
                    if not np.isfinite(val):
                        return False, "nonfinite sampled nominal stress"
            return True, "finite 9-component numerical stress"
        if kind == "stress_covariance":
            # Sampled covariance test P(QF)=Q P(F), using a numerical P from W.
            # This is a deformation-range check, NOT a Rust AD comparison.
            h = CURVATURE_STEP * 0.2
            angle = 0.37
            Q = np.array(
                [
                    [np.cos(angle), -np.sin(angle), 0.0],
                    [np.sin(angle), np.cos(angle), 0.0],
                    [0.0, 0.0, 1.0],
                ]
            )

            def stress(A):
                P = np.zeros((3, 3), dtype=float)
                for i in range(3):
                    for j in range(3):
                        H = np.zeros((3, 3), dtype=float)
                        H[i, j] = h
                        P[i, j] = (w(A + H) - w(A - H)) / (2 * h)
                return P

            P0 = stress(F)
            Pq = stress(Q @ F)
            error = float(np.linalg.norm(Pq - Q @ P0))
            tol = 0.02 * max(float(np.linalg.norm(P0)), float(np.linalg.norm(Pq)), 1.0)
            return error <= tol, f"||P(QF)-Q P(F)||={error:.4g}; tol={tol:.4g}"
        if kind == "finite_tangent":
            h = CURVATURE_STEP
            for i, j in ((0, 0), (1, 1), (2, 2), (0, 1), (1, 2), (2, 0)):
                H = np.zeros((3, 3))
                H[i, j] = 1.0
                result = (w(F + h * H) - 2 * center + w(F - h * H)) / (h * h)
                if not np.isfinite(result):
                    return False, "nonfinite sampled tangent"
            return True, "finite sampled directional tangents"
        if kind == "sampled_strong_ellipticity":
            h = CURVATURE_STEP
            a_b = [
                ([1, 0, 0], [0, 1, 0]),
                ([0, 1, 0], [0, 0, 1]),
                ([0, 0, 1], [1, 0, 0]),
                ([1, 0, 0], [1, 0, 0]),
                ([0, 1, 0], [0, 1, 0]),
                ([1, 0, 0], [0, 0, 1]),
                ([1, 1, 1], [1, -1, 1]),
            ]
            for k in fibers.values():
                a_b.append(([1, 1, 1], k))
            for a, b in a_b:
                H = _rank_one(F, a, b, compressible)
                if H is None:
                    continue
                # Exactly volume preserving for the tangent rank-one update
                # in the incompressible case; no artificial J normalization.
                vals = []
                for step in (h, h / 2):
                    k = (w(F + step * H) - 2 * center + w(F - step * H)) / (step * step)
                    vals.append(k)
                if all(v < -CURVATURE_TOLERANCE * max(norm_scale, 1e-6) for v in vals):
                    return False, f"negative rank-one curvature {vals[0]:.4g}, {vals[1]:.4g}"
            return True, "sampled rank-one curvature nonnegative within tolerance"
        return None, f"unknown check {kind}"
    except (
        ArithmeticError,
        ZeroDivisionError,
        ValueError,
        OverflowError,
        FloatingPointError,
        TypeError,
        np.linalg.LinAlgError,
    ) as exc:
        return False, f"{type(exc).__name__}: {exc}"


def inspect_model(
    model,
    *,
    profile,
    fibers=(),
    reference_stress=1.0,
    original_ranges=None,
):
    """Map first detected failures of each test along selected paths.

    A `first_failure_bracket` is [last passing sample, first failing sample],
    refined by bisection. No continuous guarantee is claimed between samples.
    """
    profile = profile.value if hasattr(profile, "value") else str(profile)
    compressible = profile.startswith("compressible_")
    fun = model.get_numpy_function()
    if fun is None:
        return {"status": "unverified", "reason": "Cannot evaluate symbolic W", "paths": {}}
    fiber_args = {f"X{i}_Vec3": np.asarray(v, dtype=float) for i, v in enumerate(fibers, 1)}
    frames = [_material_frame(v) for v in fibers]
    # This mandatory scan is independent of optional ConstitutiveChecks and
    # Rust search-time switches. Never silently weaken it when an optional
    # post-search verification group is disabled.
    enabled = [
        "finite_energy",
        "finite_stress",
        "finite_tangent",
        "stress_covariance",
        "frame_indifference",
        "sampled_strong_ellipticity",
    ]
    if profile in (
        "incompressible_isotropic",
        "compressible_isotropic",
    ) or _material_symmetry_rotations(profile, list(fiber_args.values())):
        enabled.append("material_symmetry")
    result = {
        "status": "sampled_only",
        "checks": enabled,
        "paths": {},
        "note": "Sampled one-parameter paths, not a certified material domain. "
        "FE convergence, fit accuracy and full 3-D stability are separate.",
    }
    normalization = max(abs(float(reference_stress)), 1e-12)
    for mode, (lo, hi) in FIXED_RANGES.items():
        if mode == "volumetric" and not compressible:
            continue
        anchor = 0.0 if mode == "shear" else 1.0
        count = (
            6
            if ("anisotropic" in profile or profile.endswith("cubic")) and mode == "shear"
            else (
                3
                if ("anisotropic" in profile or profile.endswith("cubic")) and mode != "volumetric"
                else 1
            )
        )
        raw_original = (original_ranges or {}).get(mode)
        original = (
            [float(raw_original["min"]), float(raw_original["max"])]
            if raw_original is not None
            else None
        )
        if original is not None and mode == "volumetric":
            original = [v**3 for v in original]  # Rust uses stretch; scan uses J.
        path_info = {
            "original_interval": original,
            "axis": "gamma" if mode == "shear" else ("J" if mode == "volumetric" else "lambda"),
            "scanned_interval": [lo, hi],
            "orientation_samples": (3 * count if mode == "biaxial" else count)
            + (len(frames) if mode != "volumetric" else 0),
            "checks": {},
        }
        segments = _segments(lo, hi, anchor, mode, original)
        # The two sides are scanned outward from the reference state. Keep a
        # per-check interval so callers can show the last *observed passing*
        # values rather than presenting only the first failing coordinates.
        path_info["sampled_passing_intervals"] = {}
        for kind in enabled:
            sides = {}
            cache = {}

            def test(x):
                x = float(x)
                if x in cache:
                    return cache[x]
                values = []
                for orient in range(count):
                    f = deformation(mode, x, compressible, orient)
                    values.append(
                        _sample_check(
                            fun,
                            f,
                            fiber_args,
                            compressible=compressible,
                            kind=kind,
                            scale=normalization,
                            profile=profile,
                        )
                    )
                    # A generic biaxial dataset is NOT necessarily equibiaxial.
                    # Probe the two limiting mixed paths (lambda,1) and (1,lambda),
                    # including their coordinate permutations, at the same x.
                    if mode == "biaxial":
                        for lambdas in ((x, 1.0), (1.0, x)):
                            v = (
                                lambdas[0],
                                lambdas[1],
                                1.0 if compressible else 1.0 / (lambdas[0] * lambdas[1]),
                            )
                            mixed = np.diag(np.roll(v, orient))
                            values.append(
                                _sample_check(
                                    fun,
                                    mixed,
                                    fiber_args,
                                    compressible=compressible,
                                    kind=kind,
                                    scale=normalization,
                                    profile=profile,
                                )
                            )
                if mode != "volumetric":
                    # Include each configured physical axis, not just coordinate axes.
                    for frame in frames:
                        base = deformation(mode, x, compressible, 0)
                        material_f = frame @ base @ frame.T
                        values.append(
                            _sample_check(
                                fun,
                                material_f,
                                fiber_args,
                                compressible=compressible,
                                kind=kind,
                                scale=normalization,
                                profile=profile,
                            )
                        )
                if any(v[0] is False for v in values):
                    ans = next(v for v in values if v[0] is False)
                elif any(v[0] is None for v in values):
                    ans = next(v for v in values if v[0] is None)
                else:
                    ans = (True, values[0][1])
                cache[x] = ans
                return ans

            for direction, xs in segments.items():
                prev = None
                hit = None
                for x in xs:
                    ok, detail = test(x)
                    if ok is not True:
                        if prev is not None and ok is False:
                            a, b = prev, float(x)
                            for _ in range(BISECTIONS):
                                mid = 0.5 * (a + b)
                                fine, _ = test(mid)
                                if fine is True:
                                    a = mid
                                else:
                                    b = mid
                            hit = {
                                "status": "failed",
                                "first_failure_bracket": [a, b],
                                "last_passing": a,
                                "first_failing": b,
                                "reason": detail,
                            }
                        else:
                            hit = {
                                "status": "unverified" if ok is None else "failed",
                                "first_failure_bracket": None,
                                "last_passing": prev,
                                "first_failing": float(x),
                                "reason": detail,
                            }
                        break
                    prev = float(x)
                outcome = hit or {
                    "status": "no_failure_sampled",
                    "last_passing": prev,
                    "first_failure_bracket": None,
                    "reason": "no failure detected on sampled path",
                }
                outcome["tested_coordinates"] = len(cache)
                # With no passing sample (e.g. failure at F=I), there is no
                # justifiable valid range. Never replace missing data with the
                # configured baseline or the numerical scan endpoints.
                last = outcome.get("last_passing")
                outcome["sampled_passing_interval"] = (
                    [min(anchor, last), max(anchor, last)] if last is not None else None
                )
                sides[direction] = outcome
            path_info["checks"][kind] = sides
            lower = sides["lower"].get("last_passing")
            upper = sides["upper"].get("last_passing")
            # This is a continuous *coordinate interval*, but its physical
            # checks were only sampled. It must not be called a certified
            # continuous validity domain.
            path_info["sampled_passing_intervals"][kind] = (
                [float(lower), float(upper)] if lower is not None and upper is not None else None
            )
        passing = list(path_info["sampled_passing_intervals"].values())
        if all(span is not None for span in passing):
            low = max(span[0] for span in passing)
            high = min(span[1] for span in passing)
            common = [low, high] if low <= high else None
        else:
            common = None
        path_info["applicable_interval"] = common
        path_info["covers_original"] = (
            common is not None
            and original is not None
            and common[0] <= original[0]
            and common[1] >= original[1]
        )
        result["paths"][mode] = path_info
    return result
