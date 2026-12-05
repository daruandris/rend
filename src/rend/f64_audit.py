# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Independent, final-only float64 numerical-integrity check.

Only tests real, finite, scalar float64 energy evaluation on configured
physical deformation states; it does not assess reference stress, tangents,
reference stability or Legendre-Hadamard ellipticity. Those are assessed
separately by Rust search physics, optional constitutive checks, and the
sampled applicability scanner. No Rust coefficients are refitted.
"""

from __future__ import annotations

import numpy as np


def _range(config, key, legacy):
    item = (config.get("validation_ranges") or {}).get(key)
    if item is None:
        return tuple(map(float, legacy))
    return float(item["min"]), float(item["max"])


def _material_frame(direction):
    """Return a proper orthonormal reference frame with first axis along direction."""
    axis = np.asarray(direction, dtype=np.float64)
    axis = axis / np.linalg.norm(axis)
    helper = np.eye(3)[int(np.argmin(np.abs(axis)))]
    second = np.cross(axis, helper)
    second /= np.linalg.norm(second)
    return np.column_stack((axis, second, np.cross(axis, second)))


def _states(config, compressible, material_directions=()):
    amin = config.get("validation_lambda_min", 0.8)
    amax = config.get("validation_lambda_max", 1.5)
    axial = _range(config, "uniaxial", (amin, amax))
    biaxial = _range(config, "biaxial", (amin, config.get("validation_biaxial_lambda_max") or amax))
    planar = _range(config, "planar", (amin, amax))
    shear = _range(config, "shear", (0.0, config.get("validation_gamma_max", 0.5)))
    volumetric = _range(config, "volumetric", (amin, amax))
    if not compressible and (config.get("validation_ranges") or {}).get("volumetric") is not None:
        raise ValueError("Volumetric range not permitted for incompressible material")
    I = np.eye(3, dtype=np.float64)
    yield "identity", I

    def samples(pair):
        lo, hi = pair
        return (lo, 0.5 * (lo + hi), hi)

    disabled = set(config.get("disabled_validation_modes") or [])
    if "uniaxial" not in disabled:
        for l in samples(axial):
            for axis in range(3):
                f = I.copy()
                f *= 1.0 if compressible else 1.0 / np.sqrt(l)
                f[axis, axis] = l
                yield "uniaxial", f
    if "biaxial" not in disabled:
        for l1 in samples(biaxial):
            for l2 in samples(biaxial):
                yield "biaxial", np.diag([l1, l2, 1.0 if compressible else 1.0 / (l1 * l2)])
    if "planar" not in disabled:
        for l in samples(planar):
            for axis in range(3):
                diag = np.ones(3, dtype=np.float64)
                diag[axis] = l
                diag[(axis + 2) % 3] = 1.0 / l
                yield "planar", np.diag(diag)
    if compressible and "volumetric" not in disabled:
        for l in samples(volumetric):
            yield "volumetric", I * l
    if "shear" not in disabled:
        for gamma in samples(shear):
            for i, j in [(0, 1), (1, 0), (0, 2), (2, 0), (1, 2), (2, 1)]:
                f = I.copy()
                f[i, j] = gamma
                yield "shear", f

    # Reference material axes need not coincide with laboratory axes. Add
    # rotated stretches/shears, retaining exact J=1 for incompressible paths.
    for direction in material_directions:
        q = _material_frame(direction)
        if "uniaxial" not in disabled:
            for lam in samples(axial):
                d = np.diag(
                    (lam, 1.0 if compressible else lam**-0.5, 1.0 if compressible else lam**-0.5)
                )
                yield "material_uniaxial", q @ d @ q.T
        if "biaxial" not in disabled:
            for lam in samples(biaxial):
                d = np.diag((lam, lam, 1.0 if compressible else lam**-2))
                yield "material_biaxial", q @ d @ q.T
        if "planar" not in disabled:
            for lam in samples(planar):
                yield "material_planar", q @ np.diag((lam, 1.0, lam**-1)) @ q.T
        if "shear" not in disabled:
            for gamma in samples(shear):
                d = I.copy()
                d[0, 1] = gamma
                yield "material_shear", q @ d @ q.T


def _rank_one(f, a, b, compressible):
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    b = b / np.linalg.norm(b)
    if not compressible:
        normal = np.linalg.det(f) * np.linalg.solve(f.T, b)
        a = a - normal * (np.dot(a, normal) / np.dot(normal, normal))
    n = np.linalg.norm(a)
    if n < 1e-10:
        return None
    return np.outer(a / n, b)


class Float64Auditor:
    def __init__(self, config, is_compressible, fiber_directions):
        self.config = config
        self.is_compressible = is_compressible
        self.fibers = {
            f"X{i}_Vec3": np.asarray(a, dtype=np.float64)
            for i, a in enumerate(fiber_directions or [], start=1)
        }

    def check(self, model, reference_stress=1.0):
        """Numerical float64 integrity only; reference_stress kept for API compatibility."""
        func = model.get_numpy_function()
        if func is None:
            return False, "f64: symbolic expression cannot be evaluated"
        try:
            for mode, f in _states(self.config, self.is_compressible, self.fibers.values()):
                f = np.asarray(f, dtype=np.float64)
                if not np.isfinite(f).all() or np.linalg.det(f) <= 0:
                    return False, f"f64: invalid deformation gradient in {mode}"
                with np.errstate(divide="raise", over="raise", invalid="raise"):
                    value = np.asarray(func(X0_Mat3=f, **self.fibers))
                # Never cast away imaginary parts silently; float64 means real.
                if value.size != 1 or np.iscomplexobj(value) or not np.isfinite(value).all():
                    return False, f"f64: non-finite, complex, or non-scalar energy in {mode}"
                real64 = np.asarray(value, dtype=np.float64)
                if not np.isfinite(real64).all():
                    return False, f"f64: float64 conversion overflow in {mode}"
            return True, "f64 real finite scalar energy on configured sampled states"
        except Exception as exc:
            return False, f"f64 check unable to evaluate: {type(exc).__name__}: {exc}"
