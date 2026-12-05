"""Bounded property-based tests for parser and configuration robustness.

Install with ``python -m pip install -e '.[test]'``. Hypothesis shrinks any
counterexample and prints a reproducible example on failure. No Rust is used.
"""

import math
import tempfile
import warnings
import numpy as np
import pytest
from pathlib import Path

pytest.importorskip("hypothesis")
from hypothesis import given, settings, strategies as st
from rend.config import DeformationRange, EdgeWeighting, GroupWeighting, SearchConfig
from rend.input_validation import InputDataWarning, validate_csv
from rend.plot import compute_stress, generate_deformation


invalid_or_valid = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(min_value=-(10**20), max_value=10**20),
    st.floats(allow_nan=True, allow_infinity=True, width=64),
    st.text(max_size=32),
    st.lists(st.integers(), max_size=5),
)


@settings(max_examples=300, deadline=None)
@given(value=invalid_or_valid)
def test_search_numeric_config_never_crashes_unexpectedly(value):
    try:
        cfg = SearchConfig(parsimony_penalty=value)
    except (ValueError, TypeError):
        return
    assert isinstance(cfg.parsimony_penalty, (float, int))
    assert math.isfinite(cfg.parsimony_penalty)
    assert cfg.parsimony_penalty >= 0


@settings(max_examples=300, deadline=None)
@given(first=invalid_or_valid, second=invalid_or_valid)
def test_range_creation_never_crashes_unexpectedly(first, second):
    try:
        item = DeformationRange(first, second)
    except (ValueError, TypeError):
        return
    assert isinstance(item.min, (float, int)) and not isinstance(item.min, bool)
    assert isinstance(item.max, (float, int)) and not isinstance(item.max, bool)
    assert math.isfinite(item.min) and math.isfinite(item.max)
    assert item.min <= item.max


@settings(max_examples=250, deadline=None)
@given(fraction=invalid_or_valid, multiplier=invalid_or_valid)
def test_endpoint_weighting_rejects_or_normalizes_bad_types(fraction, multiplier):
    try:
        config = EdgeWeighting(head_fraction=fraction, head_multiplier=multiplier)
    except (ValueError, TypeError):
        return
    assert 0 <= config.head_fraction <= 1
    assert config.head_multiplier >= 0


@settings(max_examples=150, deadline=None)
@given(text=st.text(max_size=512))
def test_arbitrary_single_line_csv_is_either_valid_or_rejected_cleanly(text):
    # Hypothesis generates many examples per test invocation.  A pytest tmp_path
    # fixture is NOT reset between examples; isolate each one explicitly.
    with tempfile.TemporaryDirectory(prefix="rend-csv-fuzz-") as directory:
        path = Path(directory) / "random.csv"
        try:
            path.write_text(text, encoding="utf-8")
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", InputDataWarning)
                rows = validate_csv(
                    path,
                    profile="incompressible_isotropic",
                    is_compressible=False,
                    config={},
                    stress_unit="MPa",
                )
        except (ValueError, OSError, UnicodeError):
            return
        assert rows
        assert all(
            row["test_type"] in ("uniaxial", "biaxial", "shear", "volumetric")
            and row["stretches"]
            and row["stresses"]
            for row in rows
        )


@settings(max_examples=200, deadline=None)
@given(
    gamma=st.floats(min_value=-100, max_value=100, allow_nan=False),
    tag=st.sampled_from(["fs", "fn", "sf", "sn", "nf", "ns", "unknown"]),
)
def test_shear_deformation_cannot_produce_invalid_shape(gamma, tag):
    f = generate_deformation("shear", gamma, tag, False)
    assert f.shape == (3, 3)
    assert np.isfinite(f).all()
    assert np.linalg.det(f) == pytest.approx(1.0, abs=1e-8)


@settings(max_examples=100, deadline=None)
@given(stretch=st.floats(min_value=0.05, max_value=5, allow_nan=False))
def test_uniaxial_stress_calculation_is_finite_or_explicit_nan(stretch):
    def energy(X0_Mat3, **_):
        return 0.5 * float(np.sum(X0_Mat3**2))

    f = generate_deformation("uniaxial", stretch, "a", True)
    stress = compute_stress(energy, f, "uniaxial", "a", True, {})
    assert np.isfinite(stress) or np.isnan(stress)
