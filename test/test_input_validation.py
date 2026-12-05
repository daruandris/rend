"""CSV parsing is the primary guard against malformed Rust SolidDataRow input."""

import random
import string
import warnings

import pytest

from rend.input_validation import InputDataWarning, validate_csv, validate_run_config


@pytest.fixture
def write_csv(tmp_path):
    def write(text):
        path = tmp_path / "input.csv"
        path.write_text(text, encoding="utf-8")
        return path

    return write


def preflight(path, profile="incompressible_isotropic", **config):
    compressible = profile.startswith("compressible_")
    return validate_csv(
        path, profile=profile, is_compressible=compressible, config=config, stress_unit="MPa"
    )


def test_valid_isotropic_measurements(valid_csv):
    with warnings.catch_warnings(record=True):
        rows = preflight(valid_csv)
    assert len(rows) == 3
    assert rows[-1] == {
        "test_type": "uniaxial",
        "tag": "sample",
        "stretches": [1.2],
        "stresses": [1.2],
    }


@pytest.mark.parametrize(
    "csv",
    [
        "",
        "garbage",
        "TestType,Tag,Stretch_1\nuniaxial,a,1.0\n",
        "TestType,Stretch_1,Stress_1\nuniaxial,1.0,0\n",
        "TestType,Tag,Stretch_1,Stress_1\nunknown,a,1.0,0\n",
        "TestType,Tag,Stretch_1,Stress_1\nuniaxial,,1.0,0\n",
        "TestType,Tag,Stretch_1,Stress_1\nuniaxial,a,0.0,0\n",
        "TestType,Tag,Stretch_1,Stress_1\nuniaxial,a,nan,0\n",
        "TestType,Tag,Stretch_1,Stress_1\nuniaxial,a,inf,0\n",
        "TestType,Tag,Stretch_1,Stress_1\nuniaxial,a,1.0,1e400\n",
        "TestType,Tag,Stretch_1,Stress_1\nuniaxial,a,1.0,nope\n",
        "TestType,Tag,Stretch_1,Stress_1\nuniaxial,a,-1,0\n",
        "TestType,Tag,Stretch_1,Stretch_2,Stress_1\nuniaxial,a,1,0.8,0\n",
        "TestType,Tag,Stretch_1,Stress_1,Stress_2\nuniaxial,a,1,0,0\n",
        "TestType,Tag,Stretch_1,Stretch_2,Stretch_3,Stress_1\nuniaxial,a,1,,1,0\n",
        "TestType,Tag,Stretch_1,Stress_1\nvolumetric,a,1,0\n",
    ],
)
def test_invalid_csv_is_rejected_before_rust(csv, write_csv):
    with pytest.raises((ValueError, OSError)):
        preflight(write_csv(csv))


def test_missing_file_rejected(tmp_path):
    with pytest.raises(FileNotFoundError):
        preflight(tmp_path / "does_not_exist.csv")


def test_case_insensitive_duplicate_columns(write_csv):
    with pytest.raises(ValueError, match="Duplicate|duplicate"):
        preflight(write_csv("TestType,Tag,Stretch_1,stretch_1,Stress_1\nuniaxial,a,1,1,0\n"))


def test_biaxial_equal_stretches_required_for_single_stress(write_csv):
    csv = "TestType,Tag,Stretch_1,Stretch_2,Stress_1\nbiaxial,b,1.1,1.2,0.4\n"
    with pytest.raises(ValueError, match="equibiaxial"):
        preflight(write_csv(csv))


@pytest.mark.parametrize(
    ("profile", "data", "fibers"),
    [
        (
            "incompressible_anisotropic",
            "TestType,Tag,Stretch_1,Stretch_2,Stress_1\nuniaxial,a,1.1,0.96,0.4\n",
            [[1.0, 0.0, 0.0]],
        ),
        (
            "compressible_isotropic",
            "TestType,Tag,Stretch_1,Stretch_2,Stress_1\nuniaxial,a,1.1,0.96,0.4\n",
            [],
        ),
        ("compressible_isotropic", "TestType,Tag,Stretch_1,Stress_1\nvolumetric,a,0.9,0.3\n", []),
    ],
)
def test_supported_physical_loading_modes(profile, data, fibers, write_csv):
    with warnings.catch_warnings(record=True):
        assert len(preflight(write_csv(data), profile, fiber_directions=fibers)) == 1


@pytest.mark.parametrize("tag", ["fs", "fn", "sf", "sn", "nf", "ns", "unknown"])
def test_shear_tag_conventions_accepted_with_warning_if_needed(tag, write_csv):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        data = preflight(write_csv(f"TestType,Tag,Stretch_1,Stress_1\nshear,{tag},0.2,1.1\n"))
    assert data[0]["tag"] == tag
    if tag == "unknown":
        assert any("defaults to F12" in str(w.message) for w in caught)


PLANAR_HEADER = "TestType,Tag,Stretch_1,Stretch_2,Stretch_3,Stress_1,Stress_2\n"


@pytest.mark.parametrize(
    "profile,fibers",
    [
        ("incompressible_isotropic", []),
        ("incompressible_anisotropic", [[1, 0, 0]]),
        ("incompressible_anisotropic_dispersive", [[1, 0, 0], [0, 1, 0]]),
        ("compressible_isotropic", []),
        ("compressible_cubic", [[1, 0, 0], [0, 1, 0], [0, 0, 1]]),
    ],
)
def test_native_planar_mixed_with_other_measurements(profile, fibers, write_csv):
    compressible = profile.startswith("compressible")
    stretches = [(0.8, 1.0, 1.08), (1.0, 1.0, 1.0), (1.2, 1.0000005, 0.91)]
    axial, thickness = ("1,1" if compressible else "1," if "anisotropic" in profile else ",").split(
        ","
    )
    csv = PLANAR_HEADER + f"uniaxial,a,1,{axial},{thickness},0,\nshear,pure_shear,-0.2,,,0.1,\n"
    for (lam, constraint, t), stress in zip(stretches, (-0.3, 0, 0.4)):
        extras = f"{constraint},{t}" if compressible else ","
        csv += f"planar,arbitrary branch,{lam},{extras},{stress},\n"
    with pytest.warns(InputDataWarning, match="defaults to F12"):
        rows = preflight(write_csv(csv), profile, fiber_directions=fibers)
    assert rows[1] == {
        "test_type": "shear",
        "tag": "pure_shear",
        "stretches": [-0.2],
        "stresses": [0.1],
    }
    assert [row["stretches"] for row in rows[2:]] == [
        list(s if compressible else s[:1]) for s in stretches
    ]
    assert [row["stresses"] for row in rows[2:]] == [[-0.3], [0], [0.4]]
    assert all(row["tag"] == "arbitrary branch" for row in rows[2:])


@pytest.mark.parametrize(
    "compressible,fields",
    [
        (True, "1.2,1,,0.4,"),
        (True, "0.8,1,,-0.3,"),
        (True, "0.8,,1.08,-0.3,"),
        (True, "0.8,0.99,1.08,-0.3,"),
        (True, "0.8,1,0,-0.3,"),
        (True, "0.8,1,inf,-0.3,"),
        (True, "0.8,1,1.08,-0.3,0.2"),
        (False, "1.2,1,,0.4,"),
        (False, "0.8,,,-0.3,0.2"),
        (False, "0,,,0,"),
        (False, "-0.1,,,0,"),
        (False, "NaN,,,0,"),
        (False, "Inf,,,0,"),
        (False, ",,,0,"),
    ],
)
def test_rejects_malformed_planar_rows(compressible, fields, write_csv):
    csv = PLANAR_HEADER + "uniaxial,a,1,1,1,0,\n" + f"planar,a,{fields}\n"
    with pytest.raises(ValueError, match=r"CSV (?:line 3|3\. sor)"):
        validate_csv(write_csv(csv), is_compressible=compressible)


@pytest.mark.parametrize("lam", [0.8, 1.2])
def test_planar_thickness_error_identifies_missing_measurement(lam, write_csv):
    with pytest.raises(ValueError, match=r"CSV line 2: .*Stretch_3=measured thickness"):
        validate_csv(write_csv(PLANAR_HEADER + f"planar,p,{lam},1,,0.4,\n"), is_compressible=True)


def test_cli_rejects_removed_shear_option(write_csv):
    from rend.input_validation import main

    path = write_csv(PLANAR_HEADER + "planar,p,1,,,0,\n")
    with pytest.raises(SystemExit) as exc:
        main(
            [
                str(path),
                "--profile",
                "incompressible_isotropic",
                "--shear-interpretation",
                "simple_shear",
            ]
        )
    assert exc.value.code == 2


@pytest.mark.parametrize(
    "config,compressible,unit",
    [
        ({"profile": "unknown"}, False, "MPa"),
        ({"profile": "compressible_isotropic"}, False, "MPa"),
        ({"profile": "incompressible_isotropic"}, False, "bar"),
        ({"profile": "incompressible_anisotropic"}, False, "MPa"),
        ({"profile": "incompressible_isotropic", "validation_ellipticity_step": 0.2}, False, "MPa"),
        ({"profile": "incompressible_isotropic", "train_subset_size": 31}, False, "MPa"),
        ({"profile": "incompressible_isotropic", "generations": 0}, False, "MPa"),
    ],
)
def test_rust_preflight_config_is_rejected(config, compressible, unit):
    with pytest.raises((ValueError, TypeError)):
        validate_run_config(config, compressible, unit)


def test_extra_column_reports_warning_and_does_not_modify_data(write_csv):
    path = write_csv("TestType,Tag,Stretch_1,Stress_1,Comment\nuniaxial,a,1.1,1.2,ignored\n")
    with warnings.catch_warnings(record=True) as recorded:
        warnings.simplefilter("always", InputDataWarning)
        rows = preflight(path)
    assert rows[0]["stresses"] == [1.2]
    assert any("Unused CSV columns" in str(w.message) for w in recorded)


def test_random_bounded_csv_inputs_never_escape_with_unexpected_exception(write_csv):
    """Deterministic grammar fuzzing; no native engine/process is involved."""
    rng = random.Random(20261026)
    tokens = [
        "1",
        "1.1",
        "-1",
        "0",
        "NaN",
        "inf",
        "",
        "abc",
        "1e400",
        "0.8",
        "0.2",
        "  ",
        "3.14159",
        '"quoted"',
    ]
    modes = ["uniaxial", "biaxial", "shear", "volumetric", "bad", ""]
    for _ in range(250):
        columns = ["TestType", "Tag", "Stretch_1", "Stress_1"]
        if rng.random() < 0.3:
            columns.insert(3, "Stretch_2")
        if rng.random() < 0.2:
            columns.append("Stress_2")
        data = [
            rng.choice(modes),
            rng.choice(["tag", "fs", "", "A"]),
            *[rng.choice(tokens) for _ in range(len(columns) - 2)],
        ]
        path = write_csv(",".join(columns) + "\n" + ",".join(data) + "\n")
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", InputDataWarning)
                parsed = preflight(path)
        except (ValueError, FileNotFoundError):
            continue
        assert len(parsed) == 1
        for row in parsed:
            assert row["test_type"] in ("uniaxial", "biaxial", "shear", "volumetric")
            assert row["stretches"] and row["stresses"]
