# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Generate a CalculiX ABAQUSNL UMAT shared-library source."""

from importlib.resources import files
from pathlib import Path

import sympy as sp

from ... import _FORTRAN_OUTPUT_LICENSE, UnsupportedMaterialExport
from ...invariants import fortran_assignments, invariant_energy, profile_name


def generate_calculix_umat(model, *, profile):
    """Return a finite-strain UMAT for a compressible isotropic energy."""
    material = invariant_energy(model)
    if profile_name(profile) != "compressible_isotropic":
        raise UnsupportedMaterialExport(
            "CalculiX ABAQUSNL requires a compressible isotropic material with a volumetric response"
        )
    # Factor out common terms to catch cancelled derivatives without expanding
    # nested fitted expressions just to test for a missing volume dependency.
    if sp.factor_terms(material.gradient[2]).is_zero is True:
        raise UnsupportedMaterialExport("CalculiX ABAQUSNL requires J-dependent energy")

    outputs = [("w", material.expression)]
    outputs.extend((f"dw({i})", value) for i, value in enumerate(material.gradient, 1))
    outputs.extend((f"d2w({i})", value) for i, value in enumerate(material.hessian, 1))
    declarations, assignments, helpers = fortran_assignments(outputs)
    template = files(__package__).joinpath("umat.f90.in").read_text(encoding="utf-8")
    return "\n".join(
        [
            *_FORTRAN_OUTPUT_LICENSE,
            template.rstrip(),
            "subroutine invariant_response(BI1,BI2,AJ,w,dw,d2w)",
            "real(kind=8), intent(in) :: BI1,BI2,AJ",
            "real(kind=8), intent(out) :: w,dw(3),d2w(6)",
            *declarations,
            *assignments,
            "end subroutine invariant_response",
            *helpers,
            "end subroutine umat",
            "",
        ]
    )


def write_calculix_umat(model, destination, *, profile):
    """Write the Fortran source to compile and load through ABAQUSNL."""
    source = generate_calculix_umat(model, profile=profile)
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(source, encoding="utf-8")
    return target
