"""Exercise JSON export, the compiled UMAT, and dynamically loaded CalculiX jobs."""

import ctypes
import json
import os
from pathlib import Path
import subprocess

import numpy as np
import pytest
from scipy.linalg import expm

from rend.json_interchange import export_solver_from_json, load_material_json
from rend.model import MaterialModel
from rend.report import write_report
from rend.solver_integration import UnsupportedMaterialExport
from rend.solver_integration.calculix.abaqusnl import generate_calculix_umat
from rend.solver_integration.uhyper import verify_compiled_uhyper


FIXTURES = Path(__file__).parent / "solver_materials"
BENCHMARK = FIXTURES / "benchmark_cases"
NODES = np.array(
    [
        [0, 0, 0],
        [1, 0, 0],
        [1, 1, 0],
        [0, 1, 0],
        [0, 0, 1],
        [1, 0, 1],
        [1, 1, 1],
        [0, 1, 1],
    ]
)
ROW, COL = (0, 1, 2, 0, 0, 1), (0, 1, 2, 1, 2, 2)


def _benchmark_cases(backend):
    index = BENCHMARK / "index.json"
    if not os.environ.get("REND_CCX") or not index.is_file():
        return []
    return [
        pytest.param(BENCHMARK / case["file"], id=case["file"])
        for case in json.loads(index.read_text(encoding="utf-8"))["cases"]
        if backend in case["backends"]
    ]


def _record_benchmark_case(path, output_dir):
    (output_dir / "material.json").write_bytes(path.read_bytes())
    (output_dir / "case.txt").write_text(
        path.relative_to(BENCHMARK).as_posix() + "\n", encoding="utf-8"
    )


def test_unsupported_operators_are_reported_for_both_solvers(api_kwargs, tmp_path):
    from rend import MaterialRegressor

    regressor = MaterialRegressor(
        **api_kwargs,
        export_json=True,
        export_uhyper=True,
        export_calculix_umat=True,
    )
    model = MaterialModel("I4(C(X0_Mat3), Vec3(1,0,0)) - 1", complexity=3, mse=0.1)
    regressor._export_materials([model], tmp_path)
    assert model.json_path.is_file()
    report = write_report(
        name="Export errors",
        profile=regressor.profile,
        config=regressor.request,
        elapsed=0,
        models=[model],
        plotter=None,
        output_dir=tmp_path,
    )
    html = report.read_text(encoding="utf-8")
    assert "Abaqus UHYPER" in html and "CalculiX ABAQUSNL UMAT" in html
    assert html.count("Unsupported operator or operand: I4_func") == 2
    assert not list(tmp_path.glob("*.f90"))


@pytest.mark.parametrize("filename", ["shifted_barred", "coupled_raw", "softplus_i2"])
def test_json_generates_umat(filename, tmp_path):
    source = export_solver_from_json(
        FIXTURES / f"{filename}.json",
        tmp_path,
        backend="calculix_umat",
    )
    code = source.read_text(encoding="utf-8")
    assert code.startswith("! SPDX-License-Identifier: 0BSD\n")
    assert 'bind(C,name="umat_")' in code


def test_umat_rejects_j_dependencies_that_cancel():
    model = MaterialModel(
        "I1(C(X0_Mat3)) / J(C(X0_Mat3))**(2/3) - 3",
        complexity=7,
        mse=0.1,
    )
    with pytest.raises(UnsupportedMaterialExport, match="requires J-dependent energy"):
        generate_calculix_umat(model, profile="compressible_isotropic")


@pytest.fixture(scope="module", params=["shifted_barred", "coupled_raw", "softplus_i2"])
def compiled_material(request, tmp_path_factory):
    if not os.environ.get("REND_CCX"):
        pytest.skip("Set REND_CCX to the CalculiX executable with dynamic loading")
    return _compile_material(
        FIXTURES / f"{request.param}.json",
        tmp_path_factory.mktemp(request.param),
    )


def _compile_material(path, tmp_path):
    source = export_solver_from_json(path, tmp_path, backend="calculix_umat")
    library = tmp_path / ("libREND.dll" if os.name == "nt" else "libREND.so")
    compilation = subprocess.run(
        ["gfortran", "-shared", "-fPIC", str(source), "-o", str(library), "-llapack", "-lblas"],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    (tmp_path / "compiler.log").write_text(
        compilation.stdout + compilation.stderr, encoding="utf-8"
    )
    assert compilation.returncode == 0, compilation.stderr
    return load_material_json(path).get_numpy_function(), library


def _piola(energy, f):
    stress = np.empty((3, 3))
    for i, j in np.ndindex(3, 3):
        direction = np.zeros((3, 3))
        direction[i, j] = 2e-6
        stress[i, j] = (energy(X0_Mat3=f + direction) - energy(X0_Mat3=f - direction)) / 4e-6
    return stress


def _deformation(strain):
    log_stretch = np.empty((3, 3))
    log_stretch[ROW, COL] = strain * [1, 1, 1, 0.5, 0.5, 0.5]
    log_stretch[COL, ROW] = log_stretch[ROW, COL]
    return expm(log_stretch)


def _umat(library, strain):
    function = ctypes.CDLL(str(library)).umat_
    function.argtypes = [ctypes.c_void_p] * 37 + [ctypes.c_int]
    function.restype = None
    stress = np.empty(6)
    tangent = np.empty((6, 6), order="F")
    energy, spd, scd, rpl, drpldt = (ctypes.c_double() for _ in range(5))
    ndi, nshr, ntens = map(ctypes.c_int, (3, 3, 6))
    args = [
        stress.ctypes.data,
        None,
        tangent.ctypes.data,
        ctypes.byref(energy),
        ctypes.byref(spd),
        ctypes.byref(scd),
        ctypes.byref(rpl),
        np.empty(6),
        np.empty(6),
        ctypes.byref(drpldt),
        np.zeros(6),
        strain,
        *([None] * 7),
        ctypes.byref(ndi),
        ctypes.byref(nshr),
        ctypes.byref(ntens),
        *([None] * 15),
    ]
    function(*(arg.ctypes.data if isinstance(arg, np.ndarray) else arg for arg in args), 80)
    return energy.value, stress, tangent


def test_compiled_umat_matches_energy_stress_and_tangent(compiled_material):
    energy, library = compiled_material

    def cauchy(strain):
        f = _deformation(strain)
        return ((_piola(energy, f) @ f.T) / np.linalg.det(f))[ROW, COL]

    for strain in (np.full(6, 0.0), np.array([0.11, -0.02, 0.04, 0.09, -0.03, 0.06])):
        w, stress, tangent = _umat(library, strain)
        np.testing.assert_allclose(w, energy(X0_Mat3=_deformation(strain)), atol=1e-10)
        np.testing.assert_allclose(stress, cauchy(strain), atol=2e-8, rtol=2e-8)
        steps = np.eye(6) * 2e-4
        expected = np.column_stack(
            [(cauchy(strain + step) - cauchy(strain - step)) / 4e-4 for step in steps]
        )
        np.testing.assert_allclose(tangent, expected, atol=2e-5, rtol=2e-6)


def _patch_deck(f, piola):
    displacements = NODES @ (f - np.eye(3)).T
    # Leave x free on the right face. The integrated gradient of a trilinear
    # unit-cube shape function is (2*x_i - 1)/4 for each coordinate.
    forces = (2 * NODES - 1) @ piola[0] / 4
    lines = ["*NODE, NSET=NALL"]
    lines.extend(f"{i},{x},{y},{z}" for i, (x, y, z) in enumerate(NODES, 1))
    lines.extend(
        [
            "*ELEMENT, TYPE=C3D8, ELSET=EALL",
            "1,1,2,3,4,5,6,7,8",
            "*MATERIAL, NAME=@ABAQUSNL_REND",
            "*USER MATERIAL, CONSTANTS=1",
            "0.",
            "*DEPVAR",
            "1",
            "*SOLID SECTION, ELSET=EALL, MATERIAL=@ABAQUSNL_REND",
            ",",
            "*STEP, NLGEOM=YES, INC=200",
            "*STATIC",
            "0.1,1.,1.e-6,0.1",
            "*BOUNDARY",
        ]
    )
    for node, (xyz, u) in enumerate(zip(NODES, displacements), 1):
        lines.extend(f"{node},{dof},{dof},{u[dof - 1]:.12e}" for dof in (2, 3))
        if xyz[0] == 0:
            lines.append(f"{node},1,1,{u[0]:.12e}")
    lines.append("*CLOAD")
    lines.extend(
        f"{node},1,{force:.12e}" for node, force in enumerate(forces, 1) if NODES[node - 1, 0]
    )
    lines.extend(["*NODE PRINT, NSET=NALL", "U", "*EL PRINT, ELSET=EALL", "S", "*END STEP", ""])
    return "\n".join(lines), displacements


def _last_dat_block(dat, header, count, id_column, components):
    assert header in dat, dat
    section = dat.rsplit(header, 1)[1].splitlines()
    assert float(section[0].split()[-1]) == pytest.approx(1.0), section[0]
    data = [line.split() for line in section[1:] if line.strip()][:count]
    assert len(data) == count and all(len(row) == id_column + 1 + components for row in data), data
    data.sort(key=lambda row: int(row[id_column]))
    assert [int(row[id_column]) for row in data] == list(range(1, count + 1)), data
    return np.array([[float(value) for value in row[-components:]] for row in data])


def _check_calculix_patch(energy, library):
    run_dir = library.parent
    f = np.array([[1.09, 0.07, 0.03], [0.0, 0.97, -0.02], [0.0, 0.0, 1.03]])
    piola = _piola(energy, f)
    assert np.isfinite(piola).all(), "Reference stress is non-finite at the target deformation"
    deck, expected_u = _patch_deck(f, piola)
    (run_dir / "patch.inp").write_text(deck, encoding="ascii")
    env = os.environ.copy()
    search_path = "PATH" if os.name == "nt" else "LD_LIBRARY_PATH"
    env[search_path] = os.pathsep.join(filter(None, (str(run_dir), env.get(search_path))))
    log_path = run_dir / "solver.log"
    with log_path.open("w", encoding="utf-8") as stream:
        process = subprocess.run(
            [env["REND_CCX"], "-i", "patch"],
            cwd=run_dir,
            env=env,
            stdout=stream,
            stderr=subprocess.STDOUT,
            check=False,
            timeout=60,
        )
    log = log_path.read_text(encoding="utf-8", errors="replace")
    assert process.returncode == 0 and "Job finished" in log and "*ERROR" not in log, (
        f"CalculiX exited with {process.returncode}. Full output in {log_path}\n{log[-2400:]}"
    )
    dat = (run_dir / "patch.dat").read_text(encoding="ascii")
    u = _last_dat_block(dat, "displacements (", 8, id_column=0, components=3)
    stress = _last_dat_block(dat, "stresses (", 8, id_column=1, components=6)
    expected_stress = ((piola @ f.T) / np.linalg.det(f))[ROW, COL]
    np.testing.assert_allclose(u, expected_u, rtol=0, atol=3e-6)
    np.testing.assert_allclose(stress, np.tile(expected_stress, (8, 1)), rtol=1e-4, atol=3e-5)


def test_calculix_dynamically_loads_umat_and_solves_patch(compiled_material):
    _check_calculix_patch(*compiled_material)


@pytest.mark.parametrize("path", _benchmark_cases("calculix_umat"))
def test_calculix_benchmark_material(path, tmp_path):
    _record_benchmark_case(path, tmp_path)
    _check_calculix_patch(*_compile_material(path, tmp_path))


@pytest.mark.parametrize("path", _benchmark_cases("abaqus_uhyper"))
def test_benchmark_uhyper_material_point(path, tmp_path):
    _record_benchmark_case(path, tmp_path)
    material = load_material_json(path)
    source = export_solver_from_json(path, tmp_path, backend="abaqus_uhyper")
    passed, detail = verify_compiled_uhyper(material, source)
    assert passed is True, detail
