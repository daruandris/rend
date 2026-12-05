"""Public dataclasses, validation limits, operator semantics and preset mapping."""

import math

import pytest

from rend.config import (
    DeformationRange,
    EdgeWeighting,
    FEChecks,
    GroupWeighting,
    MaterialProfile,
    Operator,
    PRESET_OPERATORS,
    SearchConfig,
    ValidationRanges,
)


def test_profiles_have_consistent_capabilities():
    assert not MaterialProfile.INCOMPRESSIBLE_ISOTROPIC.compressible
    assert not MaterialProfile.COMPRESSIBLE_ISOTROPIC.anisotropic
    assert len(PRESET_OPERATORS) == len(MaterialProfile)
    assert all(PRESET_OPERATORS[p] for p in MaterialProfile)
    assert all(isinstance(op, Operator) for seq in PRESET_OPERATORS.values() for op in seq)


@pytest.mark.parametrize(
    "values", [(2, 1), (float("nan"), 1), (1, float("inf")), (True, 2), ("1", 2)]
)
def test_deformation_range_rejects_bad_values(values):
    with pytest.raises((ValueError, TypeError)):
        DeformationRange(*values)


def test_disabled_validation_modes_are_not_serialized(ranges):
    enabled, disabled = ranges.as_rust()
    assert enabled["uniaxial"] == {"min": 0.85, "max": 1.3}
    assert set(disabled) == {"planar", "volumetric"}
    assert not (set(disabled) & set(enabled))


def test_volumetric_only_for_compressible(ranges):
    vol = ValidationRanges(ranges.uniaxial, ranges.biaxial, None, None, DeformationRange(0.9, 1.1))
    with pytest.raises(ValueError, match="compressible"):
        vol.validate(MaterialProfile.INCOMPRESSIBLE_ISOTROPIC)
    vol.validate(MaterialProfile.COMPRESSIBLE_ISOTROPIC)


def test_invalid_positive_stretch(ranges):
    bad = ValidationRanges(DeformationRange(-1, 2), None, None, None)
    with pytest.raises(ValueError, match="positive"):
        bad.validate(MaterialProfile.COMPRESSIBLE_ISOTROPIC)
    ValidationRanges(None, None, None, DeformationRange(-1, 1)).validate(
        MaterialProfile.INCOMPRESSIBLE_ISOTROPIC
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("island_size", 7),
        ("island_size", 100001),
        ("num_islands", 0),
        ("num_islands", 257),
        ("max_tree_size", 4),
        ("max_tree_size", 257),
        ("mutation_max_depth", 0),
        ("mutation_max_depth", 13),
        ("tournament_size", 1),
        ("opt_iterations", 0),
        ("stagnation_threshold", 0),
        ("opt_prob", -0.1),
        ("opt_prob", 1.01),
        ("mini_batch_size", 7),
        ("mini_batch_size", 25),
        ("subset_size", 9),
        ("subset_size", 0),
        ("parsimony_penalty", float("nan")),
        ("parsimony_penalty", -1),
        ("opt_prob", float("inf")),
        ("num_islands", True),
    ],
)
def test_search_config_rejects_invalid_parameters(field, value):
    with pytest.raises((ValueError, TypeError)):
        SearchConfig(**{field: value})


def test_cross_parameter_constraints():
    with pytest.raises(ValueError, match="max_tree_size"):
        SearchConfig(max_tree_size=5, mutation_max_depth=6)
    with pytest.raises(ValueError, match="island_size"):
        SearchConfig(island_size=8, tournament_size=9)
    assert SearchConfig(subset_size=None).subset_size is None


def test_exclusion_overrides_addition():
    options = SearchConfig(
        add_operators=(Operator.ADD, Operator.SOFTPLUS), exclude_operators=(Operator.ADD,)
    )
    operators = options.resolve_operators(MaterialProfile.INCOMPRESSIBLE_ISOTROPIC)
    assert Operator.ADD not in operators
    assert Operator.SOFTPLUS in operators
    assert len(operators) == len(set(operators))


def test_matrix_arithmetic_is_opt_in_for_every_profile():
    matrix_ops = (Operator.MATRIX_ADD, Operator.MATRIX_SUBTRACT, Operator.MATRIX_SCALE)
    custom = SearchConfig(add_operators=matrix_ops)
    for profile in MaterialProfile:
        assert set(matrix_ops).isdisjoint(SearchConfig().resolve_operators(profile))
        assert set(matrix_ops).issubset(custom.resolve_operators(profile))


@pytest.mark.parametrize("ops", [([Operator.ADD], ()), (("ADD",), ()), ((), ("Basic:AddF",))])
def test_only_operator_enum_tuples_are_accepted(ops):
    with pytest.raises((ValueError, TypeError)):
        SearchConfig(add_operators=ops[0], exclude_operators=ops[1])


@pytest.mark.parametrize(
    "field,value",
    [
        ("head_fraction", -0.1),
        ("head_fraction", 1.01),
        ("tail_fraction", float("nan")),
        ("head_multiplier", -1),
        ("tail_multiplier", float("inf")),
    ],
)
def test_endpoint_weighting_limits(field, value):
    with pytest.raises(ValueError):
        EdgeWeighting(**{field: value})


def test_weighting_defaults_are_preserved():
    assert EdgeWeighting() == EdgeWeighting(0.05, 5.0, 0.05, 5.0)
    assert SearchConfig().mini_batch_size % 8 == 0


@pytest.mark.parametrize(
    "kwargs",
    [
        {"mode_weights": {"unknown": 2}},
        {"tag_weights": {123: 2}},
        {"tag_weights": {"test": float("nan")}},
        {"mode_weights": {"uniaxial": -1}},
        {"balance_tags": True, "tag_weights": {"a": 2}},
        {"balance_tags": True, "mode_weights": {"shear": 1}},
    ],
)
def test_group_weighting_rejects_conflicts_and_invalid_keys(kwargs):
    with pytest.raises((ValueError, TypeError)):
        GroupWeighting(**kwargs)


def test_group_weighting_does_not_share_mutable_defaults():
    first = GroupWeighting()
    second = GroupWeighting()
    assert first.mode_weights is not second.mode_weights


def test_planar_mode_and_curve_can_be_weighted():
    weights = GroupWeighting(mode_weights={"planar": 2.0}, tag_weights={("planar", "curve"): 0.5})
    assert weights.mode_weights["planar"] == 2.0
    assert weights.tag_weights[("planar", "curve")] == 0.5


def test_fe_requires_at_least_one_enabled_check():
    with pytest.raises(ValueError):
        FEChecks(kinematic=False, robustness=False)
    assert FEChecks(kinematic=False).robustness


def test_compressible_presets_exclude_softplus_unless_requested():
    from rend.config import MaterialProfile, PRESET_OPERATORS, SearchConfig, Operator

    for profile in (MaterialProfile.COMPRESSIBLE_ISOTROPIC, MaterialProfile.COMPRESSIBLE_CUBIC):
        assert Operator.SOFTPLUS not in PRESET_OPERATORS[profile]
        configured = SearchConfig(add_operators=(Operator.SOFTPLUS,)).resolve_operators(profile)
        assert Operator.SOFTPLUS in configured
