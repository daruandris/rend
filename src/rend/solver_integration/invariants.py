# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Convert Rend operators and differentiate W with respect to (I1bar, I2bar, J)."""

from dataclasses import dataclass
from functools import cached_property, lru_cache

import numpy as np
import sympy as sp
from sympy.core.function import ArgumentIndexError
from sympy.printing.fortran import FCodePrinter

from . import UnsupportedMaterialExport


BI1, BI2 = sp.symbols("BI1 BI2", real=True)
J = sp.Symbol("AJ", positive=True)
VARIABLES = (BI1, BI2, J)
SECOND = ((0, 0), (1, 1), (2, 2), (0, 1), (0, 2), (1, 2))
ISOTROPIC_PROFILES = {"incompressible_isotropic", "compressible_isotropic"}


class RendSigmoid(sp.Function):
    nargs = 1

    def fdiff(self, argindex=1):
        if argindex != 1:
            raise ArgumentIndexError(self, argindex)
        return self * (1 - self)


class RendSoftplus(sp.Function):
    nargs = 2

    def fdiff(self, argindex=1):
        if argindex not in (1, 2):
            raise ArgumentIndexError(self, argindex)
        return RendSigmoid(20 * (self.args[argindex - 1] - self.args[2 - argindex]))


NUMPY_FUNCTIONS = {
    "RendSoftplus": lambda a, b: np.logaddexp(20 * a, 20 * b) / 20,
    "RendSigmoid": lambda x: np.exp(-np.logaddexp(0, -x)),
}
FORTRAN_HELPERS = {
    RendSoftplus: """real(kind=8) function RendSoftplus(a,b) result(value)
real(kind=8), intent(in) :: a,b
value = max(a,b) + log(1.0d0 + exp(-20.0d0*abs(a-b)))/20.0d0
end function RendSoftplus""",
    RendSigmoid: """real(kind=8) function RendSigmoid(x) result(value)
real(kind=8), intent(in) :: x
real(kind=8) :: z
z = exp(-abs(x))
if (x >= 0.0d0) then
    value = 1.0d0/(1.0d0+z)
else
    value = z/(1.0d0+z)
end if
end function RendSigmoid""",
}


class _FortranPrinter(FCodePrinter):
    def _print_RendSoftplus(self, expr):
        a, b = (self._print(arg) for arg in expr.args)
        return f"RendSoftplus(dble({a}), dble({b}))"

    def _print_RendSigmoid(self, expr):
        return f"RendSigmoid(dble({self._print(expr.args[0])}))"


def fortran_assignments(outputs):
    """Emit shared temporary declarations, assignments, and internal functions."""
    outputs = list(outputs)
    names, expressions = zip(*outputs)
    temporaries, reduced = sp.cse(expressions, symbols=sp.numbered_symbols("tmp_"))
    declarations = [f"real(kind=8) :: {name}" for name, _ in temporaries]
    printer = _FortranPrinter({"source_format": "free", "standard": 95, "human": False})
    assignments = []
    constants = set()
    for name, expr in [*temporaries, *zip(names, reduced)]:
        parameters, unsupported, source = printer.doprint(expr, assign_to=str(name))
        if unsupported:
            terms = ", ".join(sorted(map(str, unsupported)))
            raise UnsupportedMaterialExport(f"Cannot generate Fortran for {terms}")
        constants.update(parameters)
        assignments.append(source.strip())
    declarations.extend(
        f"real(kind=8), parameter :: {name} = {value}"
        for name, value in sorted(constants, key=lambda pair: str(pair[0]))
    )
    helpers = [
        source
        for function, source in FORTRAN_HELPERS.items()
        if any(expr.has(function) for expr in expressions)
    ]
    return declarations, assignments, helpers


@dataclass(frozen=True)
class InvariantEnergy:
    expression: sp.Expr

    @cached_property
    def gradient(self):
        return tuple(self.expression.diff(var) for var in VARIABLES)

    @cached_property
    def hessian(self):
        return tuple(self.gradient[i].diff(VARIABLES[j]) for i, j in SECOND)

    @cached_property
    def j_derivatives(self):
        # UHYPER uses a different order for the third derivatives.
        return tuple(self.hessian[i].diff(J) for i in (0, 1, 3, 4, 5, 2))

    @cached_property
    def at_unit_volume(self):
        return InvariantEnergy(self.expression.subs(J, 1)) if self.expression.has(J) else self


def invariant_energy(model):
    expr = getattr(model, "_sympy_expr", None)
    if expr is None:
        raise UnsupportedMaterialExport("Symbolic energy cannot be parsed")
    return _invariant_energy(expr)


@lru_cache(maxsize=32)
def _invariant_energy(expr):
    f = sp.Symbol("X0_Mat3", commutative=False)
    c, b, e = (sp.Function(name)(f) for name in ("C_tensor", "B_tensor", "E_tensor"))
    i1 = BI1 * J ** sp.Rational(2, 3)
    i2 = BI2 * J ** sp.Rational(4, 3)
    i3 = J**2
    keys = {"I1_bar_func": BI1, "I2_bar_func": BI2}
    replacements = {sp.Function(name)(f): value for name, value in keys.items()}
    for tensor, (t1, t2, t3) in (
        (c, (i1, i2, i3)),
        (b, (i1, i2, i3)),
        (e, ((i1 - 3) / 2, (i2 - 2 * i1 + 3) / 4, (i3 - i2 + i1 - 1) / 8)),
    ):
        operators = {
            "I1_func": t1,
            "tr_func": t1,
            "I2_func": t2,
            "J2_func": t1**2 / 3 - t2,
            "J3_func": t3 - t1 * t2 / 3 + 2 * t1**3 / 27,
        }
        replacements.update({sp.Function(name)(tensor): value for name, value in operators.items()})
        replacements[sp.Function("tr_func")(tensor**2)] = t1**2 - 2 * t2
    replacements.update({sp.Function("J_func")(tensor): J for tensor in (c, b)})
    # Replace operators only. Rend's serialized subtractions and coefficients
    # remain in the energy and enter every use of the chain rule.
    energy = expr.xreplace(replacements)
    energy = energy.replace(
        lambda node: node.func.__name__ == "softplus_func" and len(node.args) in (1, 2),
        lambda node: (
            RendSoftplus(*node.args) if len(node.args) == 2 else RendSoftplus(node.args[0], 0)
        ),
    )
    supported = {sp.Add, sp.Mul, sp.Pow, sp.sin, sp.cos, sp.tanh, sp.exp, sp.log, RendSoftplus}
    unsupported = set()
    traversal = sp.preorder_traversal(energy)
    for node in traversal:
        if node.args and node.func not in supported:
            unsupported.add(str(node.func))
            traversal.skip()
    remaining = energy.free_symbols - set(VARIABLES)
    if unsupported or remaining:
        names = unsupported | ({str(var) for var in remaining} if not unsupported else set())
        raise UnsupportedMaterialExport(
            "Unsupported operator or operand: " + ", ".join(sorted(names))
        )
    if energy.is_real is False or energy.has(sp.nan, sp.zoo, sp.oo, -sp.oo):
        raise UnsupportedMaterialExport("Energy contains complex or non-finite terms")
    return InvariantEnergy(energy)


def profile_name(profile):
    return getattr(profile, "value", profile)
