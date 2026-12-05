# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""NumPy/JAX tensor primitives in Rend's leading-spatial-axes convention.

No dependency on TensorTrax. All 3-D tensor products preserve optional trailing
sample dimensions; JAX operations are selected for autodiff tracers/arrays.
"""

import numpy as np
import jax
import jax.numpy as jnp
from scipy.special import log1p as complex_log1p

jax.config.update("jax_enable_x64", True)


def _module(*values):
    if any(isinstance(v, (jax.Array, jax.core.Tracer)) for v in values):
        return jnp
    return np


def dot(a, b):
    xp = _module(a, b)
    if np.ndim(a) == 0 or np.ndim(b) == 0:
        return a * b
    if np.shape(a)[0] != np.shape(b)[0] and np.ndim(a) == np.ndim(b) == 1:
        raise ValueError("Tensor vector dimension mismatch")
    if np.ndim(a) >= 2 and np.shape(a)[:2] == (3, 3):
        if np.ndim(b) >= 2 and np.shape(b)[:2] == (3, 3):
            return xp.einsum("ij...,jk...->ik...", a, b)
        return xp.einsum("ij...,j...->i...", a, b)
    if np.ndim(b) >= 2 and np.shape(b)[:2] == (3, 3):
        return xp.einsum("i...,ij...->j...", a, b)
    return xp.einsum("i...,i...->...", a, b)


def cross(a, b):
    xp = _module(a, b)
    return xp.cross(a, b, axis=0)


def transpose(x):
    xp = _module(x)
    return xp.swapaxes(x, 0, 1)


def trace(x):
    xp = _module(x)
    return xp.trace(x, axis1=0, axis2=1)


class _Linalg:
    @staticmethod
    def det(x):
        xp = _module(x)
        if np.ndim(x) == 2:
            return xp.linalg.det(x)
        return xp.linalg.det(xp.moveaxis(x, (0, 1), (-2, -1)))

    @staticmethod
    def inv(x):
        xp = _module(x)
        if np.ndim(x) == 2:
            return xp.linalg.inv(x)
        return xp.moveaxis(xp.linalg.inv(xp.moveaxis(x, (0, 1), (-2, -1))), (-2, -1), (0, 1))


linalg = _Linalg()


def exp(x):
    return _module(x).exp(x)


def sqrt(x):
    return _module(x).sqrt(x)


def log(x):
    return _module(x).log(x)


def logaddexp(a, b):
    """Stable log(exp(a) + exp(b)), including NumPy complex-step inputs."""
    xp = _module(a, b)
    if xp is not np or not (np.iscomplexobj(a) or np.iscomplexobj(b)):
        return xp.logaddexp(a, b)

    a, b = np.broadcast_arrays(a, b)
    # Select by real part, but retain the full complex operands. Near the
    # real axis either branch is the same analytic function.
    a_dominant = a.real >= b.real
    dominant = np.where(a_dominant, a, b)
    other = np.where(a_dominant, b, a)
    # Only the nonpositive-real-part difference is exponentiated.
    # SciPy log1p also preserves very small real corrections for complex inputs.
    return dominant + complex_log1p(np.exp(other - dominant))


def vector(*coords):
    return _module(*coords).array(coords)


def maximum(a, b):
    return _module(a, b).maximum(a, b)


def minimum(a, b):
    return _module(a, b).minimum(a, b)
