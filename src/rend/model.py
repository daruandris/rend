# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

import sympy as sp
from . import tensor_math as tm
import numpy as np


def eval_C(F):
    return tm.dot(tm.transpose(F), F)


def eval_B(F):
    return tm.dot(F, tm.transpose(F))


def eval_det(X):
    return tm.linalg.det(X)


def eval_Dot(A, B):
    # Handle matrix expressions simplified to scalar constants.
    if isinstance(A, (int, float)) and isinstance(B, (int, float)):
        return A * B
    if isinstance(A, (int, float)):
        return B * float(A)  # Multiplication preserves trailing NumPy/JAX axes.
    if isinstance(B, (int, float)):
        return A * float(B)
    return tm.dot(A, B)


def eval_Cross(A, B):
    if isinstance(A, (int, float)) and isinstance(B, (int, float)):
        return np.zeros(3)
    if isinstance(A, (int, float)):
        return B * float(A)
    if isinstance(B, (int, float)):
        return A * float(B)
    return tm.cross(A, B)


def eval_Trans(X):
    if isinstance(X, (int, float)):
        return X
    return tm.transpose(X)


def eval_tr(X):
    if isinstance(X, (int, float)):
        return X * 3.0
    return tm.trace(X)


def eval_Inv(X):
    if isinstance(X, (int, float)):
        return 1.0 / (X + 1e-15)
    return tm.linalg.inv(X)


def eval_I1_bar(F):
    C = eval_C(F)
    # Avoid division by zero near the initial deformation state.
    J = tm.linalg.det(F) + 1e-15
    return tm.trace(C) * (J ** (-2.0 / 3.0))


def eval_I2_bar(F):
    C = eval_C(F)
    J = tm.linalg.det(F) + 1e-15
    I1 = tm.trace(C)
    C2 = tm.dot(C, C)
    I2 = 0.5 * (I1**2 - tm.trace(C2))
    return I2 * (J ** (-4.0 / 3.0))


def eval_I2(X):
    I1 = tm.trace(X)
    X2 = tm.dot(X, X)
    return 0.5 * (I1**2 - tm.trace(X2))


def eval_Cof(F):
    # Cofactor(F) = det(F) * F^{-T}
    inv_T = tm.transpose(tm.linalg.inv(F))
    return tm.linalg.det(F) * inv_T


def _trailing_shape(X):
    """Return tensor shape including optional NumPy/JAX trailing batch axes."""
    return np.shape(X)


def _identity_for(X):
    """Return a 3x3 identity broadcast-compatible with X."""
    I = np.eye(3)
    shape = _trailing_shape(X)

    if len(shape) > 2:
        I = I.reshape(3, 3, *([1] * (len(shape) - 2)))

    return I


def eval_E(F):
    if isinstance(F, (int, float)):
        return np.zeros((3, 3))

    C = eval_C(F)
    return 0.5 * (C - _identity_for(C))


def eval_dev(X):
    if isinstance(X, (int, float)):
        return np.zeros((3, 3))

    tr_third = tm.trace(X) / 3.0
    I = _identity_for(X)

    return X - (I * tr_third)


def eval_J2(X):
    S = eval_dev(X)
    return 0.5 * tm.trace(tm.dot(S, S))


def eval_J3(X):
    S = eval_dev(X)
    return tm.linalg.det(S)


def eval_I4(C, a):
    """Normalized fourth fiber invariant."""
    a_sq = tm.dot(a, a) + 1e-15
    Ca = tm.dot(C, a)
    return tm.dot(a, Ca) / a_sq


def eval_I5(C, a):
    """Normalized fifth fiber invariant."""
    a_sq = tm.dot(a, a) + 1e-15
    Ca = tm.dot(C, a)
    return tm.dot(Ca, Ca) / a_sq


def eval_I4_star(C, a, kappa):
    a_sq = tm.dot(a, a) + 1e-15
    I4 = tm.dot(a, tm.dot(C, a)) / a_sq
    return kappa * tm.trace(C) + (1.0 - 3.0 * kappa) * I4


def eval_I5_star(C, a, kappa):
    a_sq = tm.dot(a, a) + 1e-15
    Ca = tm.dot(C, a)
    I5 = tm.dot(Ca, Ca) / a_sq
    return kappa * tm.trace(tm.dot(C, C)) + (1.0 - 3.0 * kappa) * I5


def eval_I4_active(C, a):
    x = eval_I4(C, a) - 1.0
    delta = 0.02
    t = tm.minimum(tm.maximum(x / delta, 0.0), 1.0)
    return 1.0 + delta * (t**3 - 0.5 * t**4) + tm.maximum(x - delta, 0.0)


def eval_I8(C, a, b):
    a_sq = tm.dot(a, a) + 1e-15
    b_sq = tm.dot(b, b) + 1e-15
    return tm.dot(a, tm.dot(C, b)) / tm.sqrt(a_sq * b_sq)


def eval_I1(C):
    return tm.trace(C)


def eval_I80(a, b):
    a_sq = tm.dot(a, a) + 1e-15
    b_sq = tm.dot(b, b) + 1e-15
    ab_norm = tm.sqrt(a_sq * b_sq)
    return tm.dot(a, b) / ab_norm


def eval_J_from_C(X):
    # SymPy passes C, so J = sqrt(det(C)).
    return tm.sqrt(tm.linalg.det(X) + 1e-15)


def eval_softplus(a, b=0.0):
    """Symmetric smooth maximum with sharpness 20; NumPy/JAX compatible."""
    # Exponentially small corrections may underflow harmlessly in saturation.
    # Keep invalid, overflow and divide-by-zero errors visible to validation.
    with np.errstate(under="ignore"):
        return tm.logaddexp(20.0 * a, 20.0 * b) / 20.0


def eval_J7(C, a1, a2, a3):
    v1, v2, v3 = tm.dot(C, a1), tm.dot(C, a2), tm.dot(C, a3)
    c1, c2, c3 = tm.dot(a1, v1), tm.dot(a2, v2), tm.dot(a3, v3)
    return c1**2 + c2**2 + c3**2


def eval_J8(C, a1, a2, a3):
    v1, v2, v3 = tm.dot(C, a1), tm.dot(C, a2), tm.dot(C, a3)
    c1, c2, c3 = tm.dot(a1, v1), tm.dot(a2, v2), tm.dot(a3, v3)
    return c1**3 + c2**3 + c3**3


def eval_J9(C, a1, a2, a3):
    v1, v2, v3 = tm.dot(C, a1), tm.dot(C, a2), tm.dot(C, a3)
    c1, c2, c3 = tm.dot(a1, v1), tm.dot(a2, v2), tm.dot(a3, v3)
    d1, d2, d3 = tm.dot(v1, v1), tm.dot(v2, v2), tm.dot(v3, v3)
    return c1 * d1 + c2 * d2 + c3 * d3


class MaterialModel:
    """A single symbolic strain-energy candidate returned by discovery.

    Each instance stores the Rust-exported equation, its expression complexity
    and MSE, and a symbolic representation used by downstream plotting,
    float64 checks and FEM evaluation. A model may be present even if it
    fails post-search validation; inspect each check's status explicitly.

    Args:
        raw_equation: Equation string emitted by Rust. A leading ``W =``
            expression prefix is accepted; parsing can still fail if an
            unsupported operator occurs.
        complexity: Expression-complexity score used on the Pareto front.
        mse: Model's **dimensional**, post-search clear MSE in the input
            stress units squared. Not the variance-scaled ``target_mse``.
        latex_str: Optional LaTeX representation supplied by Rust.
        model_type: Symbolic model family identifier, default ``"W"``.

    Attributes:
        complexity: Pareto-complexity score (smaller is simpler).
        mse: Dimensional mean squared error (smaller is a better fit).
        latex: Original LaTeX text received from Rust.
        model_type: Uppercase model-family designation.
        passed_validation: Legacy aggregate FEM status: ``True`` means
            all selected FE checks passed, ``False`` indicates failure,
            and ``None`` means no aggregate outcome was established.
        failure_reason: Legacy human-readable FEM failure explanation.
        audit_status: Independent Python float64 status (``True``, ``False``
            or ``None`` if not run); initialized by the run orchestrator.
        audit_reason: Details of the float64 audit; empty if unavailable.
        numerical_warnings: Unique runtime diagnostics from checks and report evaluation.
        fe_kinematic_status: Kinematic FE test outcome, or ``None`` when
            disabled or not executed.
        fe_kinematic_reason: Explanation of a kinematic check failure.
        fe_robustness_status: Robustness FE test outcome, or ``None``
            when disabled or not executed.
        fe_robustness_reason: Explanation of a robustness check failure.

    Note:
        These objects are mutable and may acquire validation results after
        construction.
    """

    def __init__(
        self,
        raw_equation: str,
        complexity: int,
        mse: float,
        latex_str: str = "",
        model_type: str = "W",
    ):
        """Parse and store a Rust-generated constitutive candidate.

        Args:
            raw_equation: Raw symbolic equation text or ``W = ...`` expression.
            complexity: Complexity score from the Pareto front.
            mse: Dimensional clear mean squared stress error.
            latex_str: Optional pre-rendered LaTeX expression; empty by default.
            model_type: Identifier of the constitutive model, default ``"W"``.

        Note:
            Unparseable equations are retained; symbolic evaluation then returns
            ``None`` instead of making the result disappear from the report.
        """
        self._raw_equation = raw_equation
        self.complexity = complexity
        self.mse = mse
        self.latex = latex_str
        self.model_type = model_type.upper()

        eq_str = raw_equation.split("=")[-1].strip() if "=" in raw_equation else raw_equation

        self.local_dict = {
            "E": sp.Function("E_tensor"),
            "C": sp.Function("C_tensor"),
            "B": sp.Function("B_tensor"),
            "Trans": sp.Function("Trans_tensor"),
            "Cof": sp.Function("Cof_tensor"),
            "tr": sp.Function("tr_func"),
            "I1_bar": sp.Function("I1_bar_func"),
            "I2_bar": sp.Function("I2_bar_func"),
            "I2": sp.Function("I2_func"),
            "I4": sp.Function("I4_func"),
            "I5": sp.Function("I5_func"),
            "I6": sp.Function("I6_func"),
            "I7": sp.Function("I7_func"),
            "I4_active": sp.Function("I4_active_func"),
            "I8": sp.Function("I8_func"),
            "I80": sp.Function("I80_func"),
            "I4_star": sp.Function("I4_star_func"),
            "I5_star": sp.Function("I5_star_func"),
            "dI4_star": sp.Function("dI4_star_func"),
            "dI5_star": sp.Function("dI5_star_func"),
            "dev": sp.Function("dev_func"),
            "J2": sp.Function("J2_func"),
            "J3": sp.Function("J3_func"),
            "Inv": sp.Function("Inv_func"),
            "I": sp.Symbol("Identity_Mat3"),
            "Vec3": sp.Function("Vec3_func"),
            "Dot": sp.Function("Dot_func"),
            "Cross": sp.Function("Cross_func"),
            "I1": sp.Function("I1_func"),
            "J": sp.Function("J_func"),
            "softplus": sp.Function("softplus_func"),
            "J7": sp.Function("J7_func"),
            "J8": sp.Function("J8_func"),
            "J9": sp.Function("J9_func"),
            "X0_Mat3": sp.Symbol("X0_Mat3", commutative=False),
        }

        try:
            self._sympy_expr = sp.parse_expr(eq_str, local_dict=self.local_dict)
            self._free_symbols = [
                s for s in self._sympy_expr.free_symbols if str(s) != "Identity_Mat3"
            ]

            x0_sym = self.local_dict["X0_Mat3"]
            if x0_sym not in self._free_symbols:
                self._free_symbols.append(x0_sym)
        except Exception:
            # An unparseable equation is retained and reported as unevaluable.
            self._sympy_expr = None
            self._free_symbols = []

        # A candidate owns its validation state. Independent checks update these
        # fields after construction; None always means "not evaluated".
        self.passed_validation = None
        self.failure_reason = ""
        self.audit_status = None
        self.audit_reason = ""
        self.numerical_warnings = []
        self.constitutive_checks = {}
        for check in ("kinematic", "robustness", "benchmark", "convergence"):
            setattr(self, f"fe_{check}_status", None)
            setattr(self, f"fe_{check}_reason", "")

    @property
    def as_string(self) -> str:
        """Return the exact equation text exported by the Rust engine.

        Returns:
            The unmodified raw equation, including any prefix such as ``W =``.
        """
        return self._raw_equation

    @property
    def as_latex(self) -> str:
        """Provide a symbolic LaTeX representation of the equation.

        Returns:
            A string starting with ``W =`` when SymPy parsing was successful;
            otherwise the raw equation string. For the original Rust LaTeX text,
            read the separate ``latex`` attribute.
        """
        if self._sympy_expr is not None:
            return f"W = {sp.latex(self._sympy_expr, ln_notation=True)}"
        return self._raw_equation

    def get_numpy_function(self):
        """Build a callable evaluator for the symbolic strain-energy expression.

        The returned function accepts keyword arguments named after the free
        symbols in the Rust expression. ``X0_Mat3`` is the deformation-gradient
        input; directional arguments such as ``X1_Vec3`` represent supplied fibers
        when referenced by the formula. Unused keyword arguments are ignored.
        NumPy/JAX operations are used to preserve differentiation compatibility.

        Numeric evaluation can fail for invalid logarithms, singular matrices
        or nonfinite intermediate values.

        Returns:
            (Callable | None): Keyword-based energy evaluator for a parsed
                expression, or ``None`` when parsing failed.

        Examples:
            >>> # evaluate = model.get_numpy_function()
            >>> # if evaluate is not None:
            >>> #     energy = evaluate(X0_Mat3=np.eye(3))
        """
        if self._sympy_expr is None:
            return None

        # Use differentiable NumPy/JAX mathematical operations.
        modules = [
            {
                "E_tensor": eval_E,
                "C_tensor": eval_C,
                "B_tensor": eval_B,
                "Trans_tensor": eval_Trans,
                "Cof_tensor": eval_Cof,
                "tr_func": eval_tr,
                "I1_bar_func": eval_I1_bar,
                "I2_bar_func": eval_I2_bar,
                "I2_func": eval_I2,
                "I4_func": eval_I4,
                "I5_func": eval_I5,
                "I6_func": eval_I4,
                "I7_func": eval_I5,
                "I4_active_func": eval_I4_active,
                "I8_func": eval_I8,
                "I80_func": eval_I80,
                "I4_star_func": eval_I4_star,
                "I5_star_func": eval_I5_star,
                "dev_func": eval_dev,
                "J2_func": eval_J2,
                "J3_func": eval_J3,
                "Inv_func": eval_Inv,
                "Identity_Mat3": np.eye(3),
                "Vec3_func": tm.vector,
                "Dot_func": eval_Dot,
                "Cross_func": eval_Cross,
                "exp": tm.exp,
                "log": tm.log,
                "sqrt": tm.sqrt,
                "I1_func": eval_I1,
                "J_func": eval_J_from_C,
                "softplus_func": eval_softplus,
                "J7_func": eval_J7,
                "J8_func": eval_J8,
                "J9_func": eval_J9,
            },
            tm,  # Fallback
        ]

        raw_func = sp.lambdify(self._free_symbols, self._sympy_expr, modules=modules)

        # Determine the free symbols required by the compiled expression.
        valid_args = set(str(s) for s in self._free_symbols)

        # Ignore unused named inputs when calling the expression.
        def wrapper(**kwargs):
            filtered_kwargs = {k: v for k, v in kwargs.items() if k in valid_args}
            return raw_func(**filtered_kwargs)

        return wrapper

    def get_jax_function(self):
        """Differentiable W(F, **directions) evaluator with JAX float64 arrays."""
        fun = self.get_numpy_function()
        if fun is None:
            return None
        import jax.numpy as jnp

        def evaluate(**kwargs):
            return jnp.asarray(fun(**kwargs), dtype=jnp.float64)

        return evaluate
