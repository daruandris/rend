# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Offline ABAQUS/Standard UHYPER verification decks.

These are user-executable input decks; producing them is NOT evidence that
Abaqus accepted a subroutine. Call using a vendor edition with user-subroutine
support and record the job status/results against the reference manifest.
"""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import numpy as np


_NODES = np.array(
    [[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]],
    dtype=float,
)


def _reference(model, f, *, compressible):
    try:
        energy = model.get_numpy_function()

        def w(x):
            return float(np.asarray(energy(X0_Mat3=x)).reshape(-1)[0])

        result = {"energy": w(f)}
        if compressible:
            h = 1e-5
            p = np.zeros((3, 3))
            for i in range(3):
                for j in range(3):
                    d = np.zeros((3, 3))
                    d[i, j] = h
                    p[i, j] = (w(f + d) - w(f - d)) / (2 * h)
            result["first_piola_P"] = p.tolist()
            result["cauchy_stress"] = ((p @ f.T) / np.linalg.det(f)).tolist()
        else:
            result["first_piola_P"] = None
            result["note"] = "Incompressible pressure is not determined by W alone"
        return result
    except Exception as exc:
        return {
            "error": f"{type(exc).__name__}: {exc}",
            "note": "No independent Python constitutive result available",
        }


def write_uhyper_manual_deck(model, source, destination, *, profile, deformation=None):
    """Generate a fully prescribed unit-hex UHYPER patch and expectation JSON.

    The deck uses C3D8H for incompressibility, C3D8 otherwise. It does not
    compare results automatically; users must run Abaqus and evaluate the
    ODB/field outputs. This is an intentionally small fixed-kinematics test.
    """
    pname = profile.value if hasattr(profile, "value") else str(profile)
    if pname not in ("compressible_isotropic", "incompressible_isotropic"):
        raise ValueError("UHYPER manual decks only cover isotropic supported profiles")
    compressible = pname.startswith("compressible_")
    f = np.array(
        deformation
        if deformation is not None
        else (
            [[1.1, 0.07, 0], [0, 0.97, 0], [0, 0, 1.02]]
            if compressible
            else [[1.1, 0.06, 0], [0, 1.0, 0], [0, 0, 1 / 1.1]]
        ),
        dtype=float,
    )
    if f.shape != (3, 3) or not np.isfinite(f).all() or np.linalg.det(f) <= 0:
        raise ValueError("Manual deck requires a real 3x3 orientation-preserving F")
    if not compressible and abs(np.linalg.det(f) - 1) > 1e-8:
        raise ValueError("Incompressible UHYPER deck requires det(F)=1")
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    type_name = "COMPRESSIBLE" if compressible else "INCOMPRESSIBLE"
    elem = "C3D8" if compressible else "C3D8H"
    lines = [
        "** Rend manual integration test. NOT Abaqus-executed or qualified.",
        "** Fully prescribed affine F: material interface & stress verification only.",
        "*HEADING",
        "Rend UHYPER single hexahedron check",
        "*NODE",
    ]
    for i, (x, y, z) in enumerate(_NODES, 1):
        lines.append(f"{i}, {x:.8f}, {y:.8f}, {z:.8f}")
    lines += [
        "*ELEMENT, TYPE=" + elem + ", ELSET=EALL",
        "1, 1, 2, 3, 4, 5, 6, 7, 8",
        "*NSET, NSET=ALLNODES, GENERATE",
        "1, 8, 1",
        "*MATERIAL, NAME=RENDMATERIAL",
        "*HYPERELASTIC, USER, FORMULATION=INVARIANT, TYPE=" + type_name,
        "*SOLID SECTION, ELSET=EALL, MATERIAL=RENDMATERIAL",
        ",",
        "*STEP, NAME=AFFINE, NLGEOM=YES",
        "*STATIC",
        "0.05, 1.0, 1e-8, 0.1",
        "*BOUNDARY",
    ]
    displacements = _NODES @ (f - np.eye(3)).T
    for i, row in enumerate(displacements, 1):
        for axis, value in enumerate(row, 1):
            lines.append(f"{i}, {axis}, {axis}, {float(value):.16e}")
    lines += [
        "*OUTPUT, FIELD, FREQUENCY=1",
        "*NODE OUTPUT, NSET=ALLNODES",
        "U, RF",
        "*ELEMENT OUTPUT, ELSET=EALL",
        "S, LE",
        "*END STEP",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")
    expected = {
        "execution_status": "not_executed",
        "generator": "Rend UHYPER manual-check test deck",
        "limitations": "Fully prescribed one-element path, not free-DOF mesh convergence",
        "solver": "Abaqus/Standard",
        "material_profile": pname,
        "deformation_gradient_F": f.tolist(),
        "nodal_displacements": displacements.tolist(),
        "source_file": Path(source).name,
        "source_sha256": sha256(Path(source).read_bytes()).hexdigest(),
        "input_deck": path.name,
        "example_command": f"abaqus job={path.stem} user={Path(source).name} interactive",
        "reference": _reference(model, f, compressible=compressible),
        "comparison_instructions": (
            "Run using Abaqus/Standard with supported user subroutines. "
            "Check job success and stress S; compare measured Cauchy tensor "
            "with reference for compressible cases. Extract RF and U to check "
            "reaction balance. For incompressible cases hydrostatic stress is "
            "undetermined by W without boundary-conditions/pressure solve. "
            "A successful job is necessary but not sufficient for qualification."
        ),
    }
    manifest = path.with_suffix(".expected.json")
    manifest.write_text(json.dumps(expected, indent=2, allow_nan=False), encoding="utf-8")
    return path, manifest
