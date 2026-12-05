"""Regressions for optional verification, JSON, Fortran UHYPER (no FEM required)."""

from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
import json
import shutil
import subprocess

import numpy as np
import pytest
import sympy as sp

from rend.constitutive import ConstitutiveChecks, ConstitutiveVerifier
from rend.config import MaterialProfile
from rend.material_export import write_material_json
from rend.solver_export import (
    generate_abaqus_uhyper,
    write_abaqus_uhyper,
    compile_fortran_syntax,
    UnsupportedMaterialExport,
)


class FakeModel:
    complexity = 7
    mse = 0.003
    audit_status = None
    audit_reason = ""
    as_string = "(W = dummy)"  # overwritten when testing parser model

    def get_numpy_function(self):
        return lambda **k: (
            0.5
            * (
                np.sum(np.asarray(k["X0_Mat3"]) ** 2) / np.linalg.det(k["X0_Mat3"]) ** (2.0 / 3.0)
                - 3
            )
        )


@pytest.mark.parametrize(
    "profile,fibers",
    [
        ("incompressible_isotropic", ()),
        ("incompressible_anisotropic", ((1, 0, 0),)),
        ("incompressible_anisotropic_dispersive", ((1, 0, 0), (0, 1, 0))),
        ("compressible_isotropic", ()),
    ],
)
def test_verifier_runs_for_all_five_profiles(profile, fibers):
    config = {"validation_ranges": {}, "disabled_validation_modes": ["volumetric"]}
    checks = ConstitutiveChecks(max_states=2)
    result = ConstitutiveVerifier(
        config, profile=profile, material_directions=fibers, checks=checks
    ).verify(FakeModel())
    assert result["objectivity"].passed is True
    assert result["stress_covariance"].passed is True
    assert result["stress"].passed is True
    assert result["reference"].passed is True
    assert "energy" not in result  # Neither a Rust oracle nor a unit proof is implemented
    assert "units" not in result
    # Symmetry generators are now derived from configured fiber axes, not skipped.
    assert result["material_symmetry"].passed is True
    assert result["tangent"].passed is True


def test_checks_can_be_disabled():
    checks = ConstitutiveChecks(
        objectivity=False,
        tangent=False,
        stress_covariance=False,
        material_symmetry=False,
        reference=False,
        domain=False,
        stress=False,
    )
    result = ConstitutiveVerifier(
        {"disabled_validation_modes": ["uniaxial", "biaxial", "planar", "shear"]},
        profile="compressible_isotropic",
        checks=checks,
    ).verify(FakeModel())
    assert all(x.passed is None for x in result.values())


def test_invalid_settings_rejected():
    with pytest.raises(ValueError):
        ConstitutiveChecks(relative_tolerance=3)
    with pytest.raises(TypeError):
        ConstitutiveChecks(energy=1)


def symbolic_model():
    x = sp.Symbol("X0_Mat3", commutative=False)
    i1 = sp.Function("I1_bar_func")
    j = sp.Function("J_func")
    c = sp.Function("C_tensor")
    expr = sp.Rational(1, 2) * (i1(x) - 3) + sp.Rational(5, 2) * (j(c(x)) - 1) ** 2
    return SimpleNamespace(
        _sympy_expr=expr,
        local_dict={
            "X0_Mat3": x,
            "I1_bar": i1,
            "I2_bar": sp.Function("I2_bar_func"),
            "C": c,
            "J": j,
            "I1": sp.Function("I1_func"),
            "I2": sp.Function("I2_func"),
        },
        as_string="W = " + str(expr),
        complexity=12,
        mse=0.01,
    )


def test_json_has_tree_and_evidence(tmp_path):
    model = symbolic_model()
    path = write_material_json(model, tmp_path / "a.json", profile="compressible_isotropic")
    data = json.loads(path.read_text())
    assert set(data) == {"schema", "profile", "unit", "material_directions", "expr", "validation"}
    assert data["schema"] == "rend.material.v4"
    assert data["material_directions"] == []
    assert data["expr"]["kind"] == "operation"
    assert data["profile"] == "compressible_isotropic"
    assert data["validation"] == {"base": {}, "extended": {}}


@pytest.mark.skipif(shutil.which("gfortran") is None, reason="gfortran not available")
def test_compiled_uhyper_calculates_energy_and_derivatives(tmp_path):
    model = symbolic_model()
    path = write_abaqus_uhyper(model, tmp_path / "uhyper.f90", profile="compressible_isotropic")
    compiled, message = compile_fortran_syntax(path)
    assert compiled, message
    driver = tmp_path / "driver.f90"
    driver.write_text("""program test
implicit none
real(kind=8) :: U(2), UI1(3),UI2(6),UI3(6),STATEV(1),FIELDV(1),FIELDVINC(1),PROPS(1)
call UHYPER(3.2d0,3.d0,1.1d0,U,UI1,UI2,UI3,0.d0,1, &
 'MAT',0,1,STATEV,1,FIELDV,FIELDVINC,1,PROPS)
print *, U(1),UI1(1),UI1(3),UI2(3)
end program
""")
    executable = tmp_path / "test"
    res = subprocess.run(
        ["gfortran", str(path), str(driver), "-o", str(executable)], capture_output=True, text=True
    )
    assert res.returncode == 0, res.stderr
    vals = [float(v) for v in subprocess.check_output([str(executable)], text=True).split()]
    np.testing.assert_allclose(
        vals, [0.5 * (3.2 - 3) + 2.5 * (0.1) ** 2, 0.5, 5 * 0.1, 5], rtol=1e-9
    )


@pytest.mark.skipif(shutil.which("gfortran") is None, reason="gfortran not available")
def test_uhyper_ui3_order_and_compiled_numerics(tmp_path):
    from rend.solver_export import verify_compiled_uhyper

    model = symbolic_model()
    x = model.local_dict["X0_Mat3"]
    j = model.local_dict["J"](model.local_dict["C"](x))
    model._sympy_expr += (j - 1) ** 3
    source = write_abaqus_uhyper(model, tmp_path / "uhyper.f90", profile="compressible_isotropic")
    status, message = verify_compiled_uhyper(model, source)
    assert status is True, message
    generated = source.read_text()
    assert "UI3(6) = 6" in generated
    assert "UI3(3) = 0" in generated


def test_uhyper_exports_mixed_derivatives_for_material_without_mullins_effect():
    model = symbolic_model()
    x = model.local_dict["X0_Mat3"]
    i1 = model.local_dict["I1_bar"](x)
    j = model.local_dict["J"](model.local_dict["C"](x))
    model._sympy_expr += (i1 - 3) * (j - 1) + (i1 - 3) ** 2 * (j - 1)
    source = generate_abaqus_uhyper(model, profile="compressible_isotropic")
    assert "UI3(1) = 2" in source
    assert "UI3(3) = 0" in source


def test_minimal_json_contains_only_machine_readable_check_statuses(tmp_path):
    from types import SimpleNamespace

    model = symbolic_model()
    model.audit_status = True
    model.audit_reason = "This text should stay in the HTML report"
    model.constitutive_checks = {
        "stress": SimpleNamespace(passed=False, detail="Failed because of a verbose reason")
    }
    from rend.material_export import package_material, write_material_json

    scope = {"uniaxial": {"min": 0.8, "max": 1.2}}
    content = package_material(
        model, profile="compressible_isotropic", stress_unit="kPa", original_ranges=scope
    )
    assert content["unit"] == "kPa"
    assert content["validation"]["base"] == {
        "rust": {"uniaxial": [0.8, 1.2]},
        "float64": {"uniaxial": [0.8, 1.2]},
        "stress": False,
    }
    assert "reason" not in json.dumps(content).lower()
    path = write_material_json(
        model, tmp_path / "material.json", profile="compressible_isotropic", stress_unit="kPa"
    )
    from rend.json_interchange import load_material_json

    assert load_material_json(path).unit == "kPa"


def test_json_validation_has_base_and_expanded_ranges(tmp_path):
    from rend.material_export import package_material
    from types import SimpleNamespace

    model = symbolic_model()
    model.audit_status = True
    model.fe_kinematic_status = False
    model.validity_domain = {
        "paths": {
            "uniaxial": {
                "original_interval": [0.8, 1.2],
                "applicable_interval": [0.5, 2.0],
                "covers_original": True,
            },
            "biaxial": {
                "original_interval": [0.9, 1.1],
                "applicable_interval": [0.9, 1.0],
                "covers_original": False,
            },
            "shear": {
                "original_interval": None,
                "applicable_interval": [-8, 8],
                "covers_original": False,
            },
        }
    }
    validation = package_material(
        model,
        profile="compressible_isotropic",
        original_ranges={"uniaxial": {"min": 0.8, "max": 1.2}, "biaxial": {"min": 0.9, "max": 1.1}},
    )["validation"]
    assert set(validation) == {"base", "extended"}
    assert validation["base"] == {
        "rust": {"uniaxial": [0.8, 1.2], "biaxial": [0.9, 1.1]},
        "float64": {"uniaxial": [0.8, 1.2], "biaxial": [0.9, 1.1]},
        "fe_kinematic": False,
    }
    assert validation["extended"] == {"uniaxial": [0.5, 2.0], "biaxial": False}


def test_json_volumetric_ranges_use_J_consistently():
    from rend.material_export import package_material

    model = symbolic_model()
    model.audit_status = True
    model.validity_domain = {
        "paths": {
            "volumetric": {
                "original_interval": [0.8**3, 1.2**3],
                "applicable_interval": [0.1, 10],
                "covers_original": True,
            }
        }
    }
    result = package_material(
        model,
        profile="compressible_isotropic",
        original_ranges={"volumetric": {"min": 0.8, "max": 1.2}},
    )["validation"]
    import numpy as np

    np.testing.assert_allclose(result["base"]["float64"]["volumetric"], [0.8**3, 1.2**3])
    assert result["extended"]["volumetric"] == [0.1, 10]
