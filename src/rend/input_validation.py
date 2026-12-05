# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Input contract for Rust SolidDataRow preparation.

Checks CSV fields and represented loading boundary conditions. It is not
material certification. Data are never silently clipped or normalized.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
import argparse
import math
import re
import warnings

import numpy as np
import pandas as pd


from .config import (
    MaterialProfile,
    StressUnit,
    MEASUREMENT_MODES,
    VALIDATION_MODES,
    SHEAR_COMPONENTS,
)
from .console import InputDataNotice, InputDataWarning, Logger

ALLOWED_MODES = MEASUREMENT_MODES
SHEAR_TAGS = frozenset(SHEAR_COMPONENTS)
FLOAT32_MAX = float(np.finfo(np.float32).max)


def _warn(message: str, stacklevel: int = 3, *, category=InputDataWarning) -> None:
    warnings.warn(message, category, stacklevel=stacklevel)


def _number(value, description, *, min_value=None):
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{description}: expected a finite number, received: {value!r}") from exc
    if not math.isfinite(number) or abs(number) > FLOAT32_MAX:
        raise ValueError(f"{description}: non-finite or not representable as float32: {value!r}")
    if min_value is not None and number < min_value:
        raise ValueError(f"{description}: minimum {min_value}, received: {number}")
    return number


def validate_run_config(config: dict, is_compressible: bool, stress_unit: str = "MPa") -> None:
    """Validate profiles, material directions, and loading intervals."""
    if not isinstance(config, dict):
        raise TypeError("config must be a dictionary.")
    if type(is_compressible) is not bool:
        raise ValueError("is_compressible must be a boolean, not a string.")
    profile = config.get("profile")
    if profile not in {member.value for member in MaterialProfile}:
        raise ValueError(
            f"Unknown profile: {profile!r}; megengedett: {', '.join(p.value for p in MaterialProfile)}"
        )
    material = MaterialProfile(profile)
    compressible, anisotropic = material.compressible, material.anisotropic
    if bool(is_compressible) != compressible:
        raise ValueError(f"profile={profile!r} and is_compressible={is_compressible} disagree.")
    if stress_unit not in {unit.value for unit in StressUnit}:
        raise ValueError("stress_unit must be Pa, kPa, or MPa. CSV measurements are not converted.")
    fibers = config.get("fiber_directions") or []
    if not isinstance(fibers, (list, tuple)) or len(fibers) > 3:
        raise ValueError("material_directions must contain at most three vectors.")
    if anisotropic and not fibers:
        raise ValueError(f"Profile {profile} requires material_directions.")
    if fibers and not anisotropic:
        _warn(
            f"Material directions specified for isotropic profile {profile}; they do not enable anisotropy."
        )
    unit_fibers = []
    for i, f in enumerate(fibers):
        if not isinstance(f, (list, tuple)) or len(f) != 3:
            raise ValueError(f"material_directions[{i}]: requires three components.")
        components = [_number(v, f"material_directions[{i}]") for v in f]
        norm = math.sqrt(sum(v * v for v in components))
        if norm < 1e-8:
            raise ValueError(f"material_directions[{i}]: zero direction vector.")
        if abs(norm - 1.0) > 0.01:
            raise ValueError(
                f"material_directions[{i}] has norm {norm:.6g}; a unit vector is required."
            )
        if abs(norm - 1.0) > 1e-5:
            _warn(
                f"material_directions[{i}] has norm {norm:.7g}; Rust does not normalize automatically."
            )
        unit_fibers.append(np.array(components) / norm)

    if profile == "compressible_cubic":
        if len(unit_fibers) != 3:
            raise ValueError(
                "compressible_cubic requires three mutually orthogonal material directions."
            )
        basis = np.asarray(fibers, dtype=float)
        if not np.allclose(basis @ basis.T, np.eye(3), atol=1e-6, rtol=0):
            raise ValueError(
                "compressible_cubic: material_directions must be an orthonormal frame (1e-6)."
            )

    ranges = config.get("validation_ranges")
    if ranges is not None:
        if not isinstance(ranges, dict):
            raise ValueError("validation_ranges must be a dictionary.")
        unknown = set(ranges) - VALIDATION_MODES
        if unknown:
            raise ValueError(f"Unknown validation modes: {', '.join(sorted(unknown))}")
        if "volumetric" in ranges and not compressible:
            raise ValueError("Volumetric validation requires a compressible profile.")
        for key, value in ranges.items():
            if not isinstance(value, dict) or set(value) != {"min", "max"}:
                raise ValueError(f"validation_ranges.{key}: requires exactly min and max.")
            lo = _number(value["min"], f"validation_ranges.{key}.min")
            hi = _number(value["max"], f"validation_ranges.{key}.max")
            if hi < lo or (key != "shear" and lo <= 0):
                raise ValueError(
                    f"validation_ranges.{key}: requires min <= max and positive principal stretches."
                )
    # Scalar limit keys are part of the private Rust wire protocol, not user API.
    wire_limits = {}
    for name, default in (
        ("validation_lambda_min", 0.8),
        ("validation_lambda_max", 1.5),
        ("validation_biaxial_lambda_max", None),
        ("validation_gamma_max", 0.5),
    ):
        val = config.get(name, default)
        if val is not None:
            v = _number(val, name)
            if v <= 0 and name not in {"validation_gamma_max"}:
                raise ValueError(f"{name}: must be positive.")
            if v < 0 and name == "validation_gamma_max":
                raise ValueError(f"{name}: must be nonnegative.")
            wire_limits[name] = v
    wire_min = wire_limits.get("validation_lambda_min", 0.8)
    wire_max = wire_limits.get("validation_lambda_max", 1.5)
    if wire_min > wire_max:
        raise ValueError("validation_lambda_min > validation_lambda_max")
    if (
        "validation_biaxial_lambda_max" in wire_limits
        and wire_limits["validation_biaxial_lambda_max"] < wire_min
    ):
        raise ValueError("validation_biaxial_lambda_max < validation_lambda_min")
    step = _number(config.get("validation_ellipticity_step", 0.04), "validation_ellipticity_step")
    if not 0.005 <= step <= 0.15:
        raise ValueError("validation_ellipticity_step must be between 0.005 and 0.15.")
    subset = config.get("train_subset_size")
    if subset is not None:
        if isinstance(subset, bool) or not isinstance(subset, int) or subset < 8 or subset % 8:
            raise ValueError(
                "train_subset_size must be divisible by 8 and at least 8 (Rust pads to 16 SIMD lanes)."
            )
    for key in ("generations",):
        if key in config and (
            isinstance(config[key], bool) or not isinstance(config[key], int) or config[key] < 1
        ):
            raise ValueError(f"{key}: must be a positive integer.")


def _columns(df: pd.DataFrame, role: str, prefixes) -> list[str]:
    seen = set()
    found = []
    for name in df.columns:
        key = str(name).strip().lower()
        if key in seen:
            raise ValueError(f"Duplicate CSV column (case-insensitive): {name}")
        seen.add(key)
        if any(key.startswith(p) for p in prefixes):
            found.append(str(name))

    def sort_key(c):
        match = re.search(r"(\d+)$", c)
        return (int(match.group(1)) if match else 0, c.lower())

    return sorted(found, key=sort_key)


def _series(row, columns, line_no, role):
    values = []
    saw_gap = False
    for c in columns:
        value = row[c]
        if pd.isna(value) or (isinstance(value, str) and not value.strip()):
            saw_gap = True
            continue
        if saw_gap:
            raise ValueError(
                f"CSV line {line_no}, {role}: a nonempty component follows a missing one ({c})."
            )
        values.append(_number(value, f"CSV {line_no}. sor, {c}"))
    if not values:
        raise ValueError(f"CSV line {line_no}: missing {role}.")
    return values


def _check_row(
    test_type,
    tag,
    stretches,
    stresses,
    profile,
    is_compressible,
    line_no,
    events,
):
    # Match the assumptions of Rust material data preparation.
    aniso = profile is not None and MaterialProfile(profile).anisotropic
    s, p = len(stretches), len(stresses)
    if test_type not in ALLOWED_MODES:
        raise ValueError(f"CSV line {line_no}: unknown TestType={test_type!r}.")
    if test_type != "shear" and min(stretches) <= 0:
        raise ValueError(f"CSV line {line_no}: principal stretches and J must be positive.")
    if test_type == "uniaxial":
        if p != 1:
            raise ValueError(
                f"CSV line {line_no}: uniaxial expects one measured P11; P22 and P33 are boundary conditions."
            )
        if profile is not None:
            if is_compressible and s not in (2, 3):
                raise ValueError(
                    f"CSV line {line_no}: compressible uniaxial requires lambda1,lambda2[,lambda3], P11."
                )
            if not is_compressible and aniso and s != 2:
                raise ValueError(
                    f"CSV line {line_no}: incompressible anisotropic uniaxial requires lambda1 and measured lambda2; lambda3=1/(lambda1*lambda2)."
                )
            if not is_compressible and not aniso and s != 1:
                raise ValueError(
                    f"CSV line {line_no}: incompressible isotropic uniaxial expects exactly one lambda1."
                )
            if is_compressible and s == 2 and aniso:
                events["equal_lateral_aniso"].add(tag)
            if is_compressible and s == 2 and not aniso:
                events["equal_lateral"].add(tag)
        if re.search(r"(?:uniaxial[_-]?[xyz]|[_-][xyz]$)", tag.lower()):
            events["uniaxial_axis"].add(tag)
    elif test_type == "biaxial":
        if p not in (1, 2):
            raise ValueError(f"CSV line {line_no}: biaxial requires P11[,P22].")
        if profile is not None:
            if is_compressible and s != 3:
                raise ValueError(
                    f"CSV line {line_no}: compressible biaxial requires measured lambda1,lambda2,lambda3."
                )
            if not is_compressible and s not in (1, 2):
                raise ValueError(
                    f"CSV line {line_no}: incompressible biaxial requires lambda1[,lambda2]."
                )
        if p == 1:
            # One stress declares equal tractions on an equibiaxial path.
            if s >= 2 and abs(stretches[0] - stretches[1]) > 1e-6:
                raise ValueError(
                    f"CSV line {line_no}: a single biaxial stress requires equibiaxial stretches (lambda1=lambda2)."
                )
            events["biaxial_implicit_stress"].add(tag)
        if s == 1:
            events["biaxial_implicit_stretch"].add(tag)
    elif test_type == "planar":
        if is_compressible:
            if s != 3 or p != 1 or not 1.0 - 1e-6 <= stretches[1] <= 1.0 + 1e-6:
                raise ValueError(
                    f"CSV line {line_no}: compressible planar requires Stretch_1=lambda1, "
                    "Stretch_2=1, Stretch_3=measured thickness stretch, and Stress_1=P11."
                )
        elif s != 1 or p != 1:
            raise ValueError(
                f"CSV line {line_no}: incompressible planar requires only Stretch_1=lambda1 and Stress_1=P11."
            )
        with np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore"):
            lam = np.float32(stretches[0])
            thickness = np.float32(stretches[2]) if is_compressible else np.float32(1) / lam
            j = lam * thickness
        if not np.isfinite(thickness) or not np.isfinite(j) or j <= 0:
            raise ValueError(
                f"CSV line {line_no}: planar deformation must have a finite positive float32 J and thickness."
            )
    elif test_type == "shear":
        if s != 1 or p != 1:
            raise ValueError(f"CSV line {line_no}: shear expects one gamma and one measured Pij.")
        if tag.lower() not in SHEAR_TAGS:
            events["shear_default_axis"].add(tag)
    elif test_type == "volumetric":
        if s != 1 or p != 1:
            raise ValueError(f"CSV line {line_no}: volumetric expects J and Cauchy pressure p.")
        if profile is not None and not is_compressible:
            raise ValueError(f"CSV line {line_no}: volumetric requires a compressible profile.")
        events["volumetric_sign"].add(tag)


def validate_csv(
    csv_path: str | Path,
    *,
    profile: str | None = None,
    is_compressible: bool = False,
    config: dict | None = None,
    stress_unit: str = "MPa",
) -> list[dict]:
    """Validate and convert CSV rows for Rust, raising errors for invalid input.

    Supply a profile for physical validation; None performs syntax checks only.
    """
    config = dict(config or {})
    if profile is not None:
        config["profile"] = profile
        validate_run_config(config, is_compressible, stress_unit)
    path = Path(csv_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"CSV file not found: {path}")
    try:
        df = pd.read_csv(path)
    except (pd.errors.ParserError, UnicodeError, OSError) as exc:
        raise ValueError(f"CSV parsing failed: {path}: {exc}") from exc
    if df.empty:
        raise ValueError(f"Empty CSV: {path}")
    if len(set(str(c).strip().lower() for c in df.columns)) != len(df.columns):
        raise ValueError("The CSV has case-insensitive duplicate column names.")
    type_col = next(
        (c for c in df.columns if str(c).strip().lower() in ("testtype", "test_type", "mode")), None
    )
    tag_col = next((c for c in df.columns if str(c).strip().lower() in ("tag", "id")), None)
    if type_col is None or tag_col is None:
        raise ValueError("CSV requires TestType and Tag columns.")
    stretch_cols = _columns(df, "stretch", ("stretch", "lam"))
    stress_cols = _columns(df, "stress", ("stress", "p11", "p22", "p33"))
    if not stretch_cols or not stress_cols:
        raise ValueError("CSV requires Stretch_1 and Stress_1 columns.")
    if any(df[c].notna().sum() == 0 for c in (stretch_cols[0], stress_cols[0])):
        raise ValueError("Stretch_1 and Stress_1 cannot be completely empty.")
    extras = set(df.columns) - {type_col, tag_col, *stretch_cols, *stress_cols}
    if extras:
        _warn(f"Unused CSV columns: {sorted(extras)}", category=InputDataNotice)

    result = []
    groups = defaultdict(list)
    events = defaultdict(set)
    for idx, row in df.iterrows():
        line_no = int(idx) + 2
        mode = str(row[type_col]).strip().lower()
        if pd.isna(row[type_col]) or not mode or mode == "nan":
            raise ValueError(f"CSV line {line_no}: missing TestType.")
        if pd.isna(row[tag_col]) or not str(row[tag_col]).strip():
            raise ValueError(f"CSV line {line_no}: missing Tag.")
        tag = str(row[tag_col]).strip()
        stretches = _series(row, stretch_cols, line_no, "stretches")
        stresses = _series(row, stress_cols, line_no, "stresses")
        _check_row(
            mode,
            tag,
            stretches,
            stresses,
            profile,
            is_compressible,
            line_no,
            events,
        )
        result.append({"test_type": mode, "tag": tag, "stretches": stretches, "stresses": stresses})
        groups[(mode, tag)].append((stretches, stresses))

    messages = {
        "equal_lateral_aniso": "Compressible anisotropic uniaxial: lambda3=lambda2 is assumed; verify transverse symmetry",
        "equal_lateral": "Compressible uniaxial: lambda3=lambda2 is assumed, requiring transverse symmetry",
        "uniaxial_axis": "Uniaxial Tag does not rotate F; loading is always along the first material axis",
        "biaxial_implicit_stress": (
            "One biaxial stress value implies P22=P11. Use it only for equibiaxial stretches with equal "
            "nominal stresses, as established by measurements or symmetry in the loading directions"
        ),
        "biaxial_implicit_stretch": "One biaxial stretch implies lambda2=lambda1",
        "shear_default_axis": "Unknown shear Tag defaults to F12/P12 shear",
        "volumetric_sign": "Volumetric Stress_1 is Cauchy pressure p (Pii=-p J^(2/3)), not PK1 stress",
    }
    for key, explanation in messages.items():
        tags = sorted(events.get(key, ()))
        if tags:
            category = InputDataNotice if key == "volumetric_sign" else InputDataWarning
            _warn(
                f"{explanation}. Affected tags: {', '.join(tags[:8])}{'…' if len(tags) > 8 else ''}.",
                category=category,
            )

    # Edge weighting depends on the original order of measurements.
    for (mode, tag), group in groups.items():
        if len(group) < 3:
            _warn(
                f"({mode},{tag}): only {len(group)} observations; insufficient alone to identify a 3D material law."
            )
            continue
        for component in range(max(len(s) for s, _ in group)):
            vals = np.asarray([s[component] for s, _ in group if component < len(s)], dtype=float)
            if len(vals) != len(group) or np.ptp(vals) < 1e-7:
                continue
            delta = np.diff(vals)
            tol = max(1e-7, float(np.ptp(vals)) * 1e-5)
            inc, dec = int((delta > tol).sum()), int((delta < -tol).sum())
            if min(inc, dec) >= 2 and min(inc, dec) > 0.03 * (len(vals) - 1):
                _warn(
                    f"({mode},{tag}): nonmonotonic Stretch_{component + 1}; check ordering and mixed loading/unloading paths."
                )
                break
        if len(group) >= 30:
            unique = len({tuple(np.round(s, 9)) for s, _ in group})
            if unique < 0.9 * len(group):
                _warn(
                    f"({mode},{tag}): {len(group) - unique} repeated states; inspect duplicates and cyclic loading."
                )
    present = {mode for mode, _ in groups}
    if profile is not None and config.get("validation_ranges"):
        missing = {
            m
            for m in config["validation_ranges"]
            if config["validation_ranges"][m] is not None and m not in present
        }
        if missing:
            _warn(
                f"No experimental curves for validation loading modes: {', '.join(sorted(missing))}. The configured physical states are still checked, but fit accuracy is unverified."
            )
    if profile is not None and config.get("train_subset_size") is not None:
        subset = config["train_subset_size"]
        if subset < len(result) and len(groups) > 1:
            _warn(
                f"subset_size={subset} samples from {len(result)} measurements across {len(groups)} curves. Sampling does not guarantee representation of every curve."
            )
    if len(present) == 1:
        _warn(
            f"Only one loading family ({next(iter(present))}) is observed; identifying general 3D W(F) is underdetermined."
        )
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Rend CSV preflight without launching Rust")
    parser.add_argument("csv", type=Path)
    parser.add_argument(
        "--profile", choices=sorted(p.value for p in MaterialProfile), required=True
    )
    parser.add_argument("--stress-unit", choices=["Pa", "kPa", "MPa"], default="MPa")
    parser.add_argument(
        "--fiber", type=float, nargs=3, action="append", help="Three components; repeatable"
    )
    args = parser.parse_args(argv)
    cfg = {
        "profile": args.profile,
        "fiber_directions": args.fiber or [],
    }
    try:
        with Logger().collect_warnings():
            rows = validate_csv(
                args.csv,
                profile=args.profile,
                is_compressible=MaterialProfile(args.profile).compressible,
                config=cfg,
                stress_unit=args.stress_unit,
            )
    except (ValueError, FileNotFoundError) as exc:
        parser.exit(2, f"[error] {type(exc).__name__}: {exc}\n")
    print(f"OK: {len(rows)} observations; modes: {dict(Counter(r['test_type'] for r in rows))}")
    print("Warnings do not stop execution; review all experimental assumptions.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
