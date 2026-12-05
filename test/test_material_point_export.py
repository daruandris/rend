"""Executable compiler checks for a cross-section of all five profiles."""

from pathlib import Path
from types import SimpleNamespace
import shutil

import numpy as np
import pytest
import sympy as sp

from rend.material_point_export import (
    write_fortran_material_point,
    verify_fortran_material_point,
    generate_fortran_material_point,
)
from rend.solver_export import UnsupportedMaterialExport
from rend.fe_convergence import compare_convergence


F = sp.Symbol("X0_Mat3", commutative=False)
C = sp.Function("C_tensor")
I1bar = sp.Function("I1_bar_func")
I4 = sp.Function("I4_func")
I4act = sp.Function("I4_active_func")
J7 = sp.Function("J7_func")
J = sp.Function("J_func")
A = sp.Symbol("X1_Vec3")
B = sp.Symbol("X2_Vec3")
D = sp.Symbol("X3_Vec3")


def make_model(expr, f):
    return SimpleNamespace(
        _sympy_expr=expr, get_numpy_function=lambda: lambda **kw: f(np.asarray(kw["X0_Mat3"]), kw)
    )


def i1b(f):
    return float(np.sum(f * f) / np.linalg.det(f) ** (2.0 / 3.0))


EXAMPLES = [
    ("incompressible_isotropic", 0.5 * (I1bar(F) - 3), (), lambda f, kw: 0.5 * (i1b(f) - 3)),
    (
        "incompressible_anisotropic",
        0.5 * (I1bar(F) - 3) + (I4(C(F), A) - 1) ** 2,
        ((1, 0, 0),),
        lambda f, kw: 0.5 * (i1b(f) - 3) + (np.dot(f[:, 0], f[:, 0]) - 1) ** 2,
    ),
    (
        "incompressible_anisotropic_dispersive",
        0.5 * (I1bar(F) - 3) + (I4act(C(F), B) - 1) ** 2,
        ((1, 0, 0), (0, 1, 0)),
        lambda f, kw: (
            0.5 * (i1b(f) - 3)
            + (
                lambda x: (
                    (
                        0.02 * (np.clip(x / 0.02, 0, 1) ** 3 - 0.5 * np.clip(x / 0.02, 0, 1) ** 4)
                        + np.maximum(x - 0.02, 0)
                    )
                    ** 2
                )
            )(np.dot(f[:, 1], f[:, 1]) - 1)
        ),
    ),
    (
        "compressible_isotropic",
        0.5 * (I1bar(F) - 3) + 5 * (J(C(F)) - 1) ** 2,
        (),
        lambda f, kw: 0.5 * (i1b(f) - 3) + 5 * (np.linalg.det(f) - 1) ** 2,
    ),
]


@pytest.mark.parametrize("profile,expr,fibers,reference", EXAMPLES, ids=[e[0] for e in EXAMPLES])
@pytest.mark.skipif(shutil.which("gfortran") is None, reason="gfortran is required")
def test_all_five_profiles_compile_and_run(tmp_path, profile, expr, fibers, reference):
    model = make_model(expr, reference)
    target = write_fortran_material_point(model, tmp_path / "kernel.f90", fibers=fibers)
    status, reason = verify_fortran_material_point(model, target, fibers=fibers)
    assert status is True, reason


def test_operator_not_implemented_fails_closed():
    model = make_model(sp.Function("UNKNOWN")(F), lambda f, kw: 0)
    with pytest.raises(UnsupportedMaterialExport, match="Unsupported"):
        generate_fortran_material_point(model)


def test_finite_element_metrics_are_really_compared():
    mesh = {
        "reaction": [1.0, 0, 0],
        "volume_mean_P": np.eye(3).tolist(),
        "integrated_energy": 1.0,
        "energy_kind": "full",
        "newton_iterations": [3, 3],
        "newton_final_residuals": [1e-9, 2e-9],
    }
    status, metrics = compare_convergence(mesh, {**mesh, "reaction": [2.0, 0, 0]})
    assert status is False
    assert metrics["reaction"]["passed"] is False
    status, metrics = compare_convergence(mesh, dict(mesh))
    assert status is True
    assert metrics["newton_coarse"]["max_iterations"] == 3
    status, metrics = compare_convergence({**mesh, "energy_kind": "distortional_only"}, mesh)
    assert status is None
    assert metrics["integrated_energy"]["passed"] is None


@pytest.mark.parametrize(
    "profile,etype", [("compressible_isotropic", "C3D8"), ("incompressible_isotropic", "C3D8H")]
)
def test_abaqus_manual_deck_with_expected_reference(tmp_path, profile, etype):
    from rend.abaqus_manual import write_uhyper_manual_deck

    source = tmp_path / "uhyper.f90"
    source.write_text("! expected custom material")
    model = make_model(0.5 * (I1bar(F) - 3), lambda f, kw: 0.5 * (i1b(f) - 3))
    deck, manifest = write_uhyper_manual_deck(
        model, source, tmp_path / "patch.inp", profile=profile
    )
    data = __import__("json").loads(manifest.read_text())
    assert f"*ELEMENT, TYPE={etype}, ELSET=EALL" in deck.read_text()
    assert data["execution_status"] == "not_executed"
    assert len(data["nodal_displacements"]) == 8
    assert len([v for v in deck.read_text().splitlines() if v.startswith("8, ")]) >= 2
    assert data["reference"]["energy"] is not None
    assert (data["reference"]["first_piola_P"] is None) == (profile == "incompressible_isotropic")


def test_immutable_rust_rejections_visible_as_own_report_section(tmp_path):
    from rend.report import write_report
    from rend.config import MaterialProfile

    path = write_report(
        name="rejected",
        profile=MaterialProfile.COMPRESSIBLE_ISOTROPIC,
        config={"generations": 3, "stress_unit": "MPa"},
        elapsed=1.0,
        models=[],
        plotter=None,
        output_dir=tmp_path,
        rejected_models=[
            {"equation": "W = 3", "complexity": 7, "clear_mse": 0.1, "reason": "rank-one unstable"}
        ],
    )
    body = path.read_text()
    assert "rank-one unstable" in body
    assert "Rust final-stage rejections (1)" in body
    assert "No models passed the final Rust screening." in body


@pytest.mark.skipif(shutil.which("gfortran") is None, reason="Fortran compiler unavailable")
def test_compiled_fortran_really_used_in_free_dof_finite_element_solve(tmp_path):
    from rend.native_fe import run_mesh_study

    # A compressible, objective Neo-Hooke-like polynomial, no ad hoc solver ABI.
    model = make_model(
        0.5 * (I1bar(F) - 3) + 30 * (J(C(F)) - 1) ** 2,
        lambda f, kw: 0.5 * (i1b(f) - 3) + 30 * (np.linalg.det(f) - 1) ** 2,
    )
    source = write_fortran_material_point(model, tmp_path / "kernel.f90")
    result = run_mesh_study(source, case="uniaxial", amplitude=0.02, meshes=(1, 2))
    assert result["compiled_fortran_used"] is True
    assert result["solver_vendor_qualified"] is False
    assert all(run["converged"] for run in result["results"])
    assert result["results"][1]["free_dofs"] > result["results"][0]["free_dofs"]
    assert result["results"][1]["energy_evaluations"] > 0


def test_native_fe_has_nonhomogeneous_bending_boundary_conditions():
    from rend.native_fe import _mesh, _fixed_nodes

    nodes, _ = _mesh(2)
    fixed = _fixed_nodes(nodes, case="bending", amplitude=0.1)
    right = [i for i, v in enumerate(nodes) if v[0] == 1.0]
    assert any(fixed[3 * i] != fixed[3 * right[0]] for i in right)
    assert any(3 * i not in fixed for i, v in enumerate(nodes) if v[0] == 0.5)


@pytest.mark.skipif(shutil.which("gfortran") is None, reason="gfortran required")
@pytest.mark.parametrize("backend", ["standalone_fortran", "abaqus_uhyper"])
def test_json_roundtrip_can_generate_and_execute_backend(tmp_path, backend):
    from rend.material_export import write_material_json
    from rend.json_interchange import load_material_json, export_solver_from_json
    from rend.solver_export import verify_compiled_uhyper

    model = make_model(
        0.5 * (I1bar(F) - 3) + 5 * (J(C(F)) - 1) ** 2,
        lambda f, kw: 0.5 * (i1b(f) - 3) + 5 * (np.linalg.det(f) - 1) ** 2,
    )
    model.as_string = "W = " + str(model._sympy_expr)
    model.complexity = 11
    model.mse = 0.01
    file = write_material_json(model, tmp_path / "sample.json", profile="compressible_isotropic")
    restored = load_material_json(file)
    source = export_solver_from_json(file, tmp_path / backend, backend=backend)
    assert source.read_text(encoding="utf-8").startswith("! SPDX-License-Identifier: 0BSD\n")
    if backend == "standalone_fortran":
        status, reason = verify_fortran_material_point(restored, source)
        assert status is True, reason
    else:
        status, reason = verify_compiled_uhyper(restored, source)
        assert status is True, reason
        assert (source.parent / "rend_uhyper_patch.inp").exists()


def test_json_roundtrip_rejects_unsupported_operator_and_tamper(tmp_path):
    from rend.material_export import write_material_json
    from rend.json_interchange import load_material_json
    from rend.solver_export import UnsupportedMaterialExport
    import json

    model = make_model(0.5 * (I1bar(F) - 3), lambda f, kw: 0)
    model.as_string = "W = 0"
    model.complexity = 2
    model.mse = 1.0
    path = write_material_json(model, tmp_path / "sample.json", profile="incompressible_isotropic")
    document = json.loads(path.read_text())
    document["expr"] = {"kind": "operation", "operator": "system", "args": []}
    path.write_text(json.dumps(document))
    with pytest.raises(UnsupportedMaterialExport, match="Unknown function"):
        load_material_json(path)
    document["expr"] = {"kind": "constant", "value": "__import__('os')"}
    path.write_text(json.dumps(document))
    with pytest.raises(UnsupportedMaterialExport, match="Unsafe"):
        load_material_json(path)


def test_json_roundtrip_preserves_material_directions_and_rejects_old_schema(tmp_path):
    import json

    from rend.json_interchange import load_material_json
    from rend.material_export import write_material_json
    from rend.solver_export import UnsupportedMaterialExport

    directions = ((0.0, 1.0, 0.0),)
    model = make_model(0.5 * (I1bar(F) - 3), lambda f, kw: 0)
    path = write_material_json(
        model,
        tmp_path / "directional.json",
        profile="incompressible_anisotropic",
        material_directions=directions,
    )
    assert load_material_json(path).material_directions == directions
    document = json.loads(path.read_text(encoding="utf-8"))
    assert document["material_directions"] == [[0.0, 1.0, 0.0]]
    document["fibers"] = document.pop("material_directions")
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(UnsupportedMaterialExport, match="material_directions"):
        load_material_json(path)
    document["schema"] = "rend.material.v3"
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(UnsupportedMaterialExport, match="Unsupported JSON interchange schema"):
        load_material_json(path)


@pytest.mark.skipif(shutil.which("gfortran") is None, reason="gfortran required")
def test_fortran_compiles_from_relative_export_directory_with_different_build_cwd(
    tmp_path, monkeypatch
):
    """Regression: Windows and POSIX relative paths fail under cwd=tempfile."""
    profile, expr, fibers, reference = EXAMPLES[0]
    model = make_model(expr, reference)
    monkeypatch.chdir(tmp_path)
    path = write_fortran_material_point(
        model, Path("results") / "model_001_energy.f90", fibers=fibers
    )
    assert not path.is_absolute()
    passed, reason = verify_fortran_material_point(model, path, fibers=fibers)
    assert passed is True, reason


@pytest.mark.skipif(shutil.which("gfortran") is None, reason="gfortran is required")
def test_symmetric_softplus_fortran_matches_python(tmp_path):
    """The solver-neutral Fortran kernel must agree with the new Softplus."""
    from rend.model import eval_softplus

    expr = sp.Function("softplus_func")(I1bar(F) - 3, sp.Float("0.25"))
    model = make_model(expr, lambda f, _: eval_softplus(i1b(f) - 3, 0.25))
    source = write_fortran_material_point(model, tmp_path / "symmetric_softplus.f90")
    ok, detail = verify_fortran_material_point(model, source)
    assert ok is True, detail
