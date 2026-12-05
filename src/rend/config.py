# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Validated, typed public settings for strain-energy discovery."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from math import isfinite
from pathlib import Path
from typing import Mapping


class MaterialProfile(str, Enum):
    """Select the material symmetry and compressibility preset.

    A profile fixes the constitutive family, whether volumetric deformation is
    supported, and the initial Rust W-operator set. The Python interface infers
    compressibility from the selected enum member; do not provide it separately.

    Attributes:
        INCOMPRESSIBLE_ISOTROPIC: Isotropic, volume-preserving material without
            preferred directions.
        INCOMPRESSIBLE_ANISOTROPIC: Volume-preserving material with explicit
            fiber directions and ordinary anisotropic invariants.
        INCOMPRESSIBLE_ANISOTROPIC_DISPERSIVE: Volume-preserving anisotropic
            material with dispersed fiber operators. Use ``SearchConfig`` to add
            the tension-only aligned fiber operator ``Operator.ACTIVE_I4``.
        COMPRESSIBLE_ISOTROPIC: Isotropic material permitting volume changes.
        COMPRESSIBLE_CUBIC: Compressible material with three mutually
            perpendicular material axes (cubic symmetry).

    Examples:
        >>> profile = MaterialProfile.INCOMPRESSIBLE_ISOTROPIC
        >>> profile.compressible
        False
    """

    INCOMPRESSIBLE_ISOTROPIC = "incompressible_isotropic"
    INCOMPRESSIBLE_ANISOTROPIC = "incompressible_anisotropic"
    INCOMPRESSIBLE_ANISOTROPIC_DISPERSIVE = "incompressible_anisotropic_dispersive"
    COMPRESSIBLE_ISOTROPIC = "compressible_isotropic"
    COMPRESSIBLE_CUBIC = "compressible_cubic"

    @property
    def compressible(self) -> bool:
        """Whether this profile permits changes in material volume.

        Returns:
            ``True`` for compressible isotropic and cubic profiles.
        """
        return self.value.startswith("compressible_")

    @property
    def anisotropic(self) -> bool:
        """Whether the profile uses explicitly supplied material directions.

        Returns:
            ``True`` for anisotropic, dispersive and cubic profiles.
        """
        return self not in (self.INCOMPRESSIBLE_ISOTROPIC, self.COMPRESSIBLE_ISOTROPIC)


class StressUnit(str, Enum):
    """Specify the physical units of measured stress and reported response.

    Values in the CSV must **already** use the selected unit. Rend does not
    convert, rescale or reinterpret the stress columns when this is changed.

    Attributes:
        PA: Pascals (Pa).
        KPA: Kilopascals (kPa).
        MPA: Megapascals (MPa).
    """

    PA = "Pa"
    KPA = "kPa"
    MPA = "MPa"


# Shared input conventions. Mode names are Rust protocol values; do not translate them.
MEASUREMENT_MODES = frozenset({"uniaxial", "biaxial", "planar", "shear", "volumetric"})
VALIDATION_MODES = MEASUREMENT_MODES
SHEAR_COMPONENTS = {
    "fs": (0, 1),
    "fn": (0, 2),
    "sf": (1, 0),
    "sn": (1, 2),
    "nf": (2, 0),
    "ns": (2, 1),
}


# Exactly the instructions used by the five W presets (including three matrix operations).
class Operator(str, Enum):
    """Available typed instructions for customizing a W-search operator set.

    Operators are instructions, not arbitrary Python functions. A search starts
    with the selected profile's built-in W preset, then applies additions and
    exclusions using ``SearchConfig``. **Exclusions take precedence**.
    See the Operator reference page for exact LaTeX definitions and the full
    instruction list of each profile.

    Attributes:
        ADD: Scalar addition, ``a + b``.
        SUBTRACT: Scalar subtraction, ``a - b``.
        MULTIPLY: Scalar multiplication, ``a * b``.
        DIVIDE: Scalar division, ``a / b``; the search must handle its domain.
        SQUARE: Scalar square, ``a ** 2``.
        CUBE: Scalar cube, ``a ** 3``.
        EXP: Scalar exponential, ``exp(a)``.
        LOG: Natural logarithm, ``ln(a)``; only valid on its real domain.
        SQRT: Square root, ``sqrt(a)``; only valid on its real domain.
        RIGHT_CAUCHY_GREEN: Construct the right Cauchy-Green tensor ``C = F.T @ F``.
        ISOCHORIC_I1: First isochoric invariant with the reference value subtracted.
        ISOCHORIC_I2: Second isochoric invariant with the reference value subtracted.
        DEVIATORIC_J2: Second invariant of a matrix's deviatoric part.
        DEVIATORIC_J3: Determinant of a matrix's deviatoric part.
        I1: First invariant of ``C``, shifted by its identity-state value.
        I2: Second invariant of ``C``, shifted by its identity-state value.
        J: Volume ratio derived from ``C`` (not reference-shifted).
        I4: Reference-shifted fourth invariant along a material fiber.
        I5: Reference-shifted fifth invariant along a material fiber.
        ACTIVE_I4: Smoothly activated fourth fiber invariant.
        DISPERSED_I4: Dispersion-adjusted fourth fiber invariant.
        DISPERSED_I5: Dispersion-adjusted fifth fiber invariant.
        I8: Reference-shifted coupling invariant for two fibers.
        SOFTPLUS: Symmetric smooth maximum, log(exp(20a) + exp(20b)) / 20.
        CUBIC_J7: Seventh cubic-symmetry invariant, shifted at identity.
        CUBIC_J8: Eighth cubic-symmetry invariant, shifted at identity.
        CUBIC_J9: Ninth cubic-symmetry invariant, shifted at identity.

    Examples:
        >>> config = SearchConfig(exclude_operators=(Operator.DIVIDE, Operator.LOG))
        >>> Operator.DIVIDE not in config.resolve_operators(MaterialProfile.INCOMPRESSIBLE_ISOTROPIC)
        True
    """

    ADD = "Basic:AddF"
    SUBTRACT = "Basic:SubF"
    MULTIPLY = "Basic:MulF"
    DIVIDE = "Basic:DivF"
    SQUARE = "Basic:SqrF"
    CUBE = "Basic:CubeF"
    EXP = "Basic:ExpF"
    LOG = "Basic:LnF"
    SQRT = "Basic:SqrtF"
    MATRIX_ADD = "Linalg:AddM3"
    MATRIX_SUBTRACT = "Linalg:SubM3"
    MATRIX_SCALE = "Linalg:ScaleM3"
    RIGHT_CAUCHY_GREEN = "Solid:RightCauchyGreenM3"
    ISOCHORIC_I1 = "Solid:IsochoricInvariant1"
    ISOCHORIC_I2 = "Solid:IsochoricInvariant2"
    DEVIATORIC_J2 = "Solid:InvariantJ2M3"
    DEVIATORIC_J3 = "Solid:InvariantJ3M3"
    I1 = "Solid:InvariantI1"
    I2 = "Solid:Invariant2M3"
    J = "Solid:InvariantJ"
    I4 = "Solid:InvariantI4"
    I5 = "Solid:InvariantI5"
    ACTIVE_I4 = "Solid:InvariantI4Active"
    DISPERSED_I4 = "Solid:DispersedI4"
    I8 = "Solid:InvariantI8"
    DISPERSED_I5 = "Solid:DispersedI5"
    SOFTPLUS = "Solid:SoftplusF"
    CUBIC_J7 = "Solid:InvariantJ7"
    CUBIC_J8 = "Solid:InvariantJ8"
    CUBIC_J9 = "Solid:InvariantJ9"


_COMMON = (
    Operator.ADD,
    Operator.SUBTRACT,
    Operator.MULTIPLY,
    Operator.SQUARE,
    Operator.EXP,
)
_ADDITIONAL_BASIC_OPERATORS = (
    Operator.SQRT,
    Operator.LOG,
    Operator.CUBE,
    Operator.DIVIDE,
)
_EXTRA = _ADDITIONAL_BASIC_OPERATORS + (
    Operator.RIGHT_CAUCHY_GREEN,
    Operator.ISOCHORIC_I1,
    Operator.ISOCHORIC_I2,
    Operator.DEVIATORIC_J2,
    Operator.DEVIATORIC_J3,
)
_ISOTROPIC = _COMMON + _EXTRA
_COMPRESSIBLE = _ISOTROPIC + (Operator.I1, Operator.I2, Operator.J)
PRESET_OPERATORS: dict[MaterialProfile, tuple[Operator, ...]] = {
    MaterialProfile.INCOMPRESSIBLE_ISOTROPIC: _ISOTROPIC,
    MaterialProfile.INCOMPRESSIBLE_ANISOTROPIC: _ISOTROPIC
    + (Operator.I4, Operator.I5, Operator.ACTIVE_I4),
    MaterialProfile.INCOMPRESSIBLE_ANISOTROPIC_DISPERSIVE: _COMMON
    + (
        Operator.RIGHT_CAUCHY_GREEN,
        Operator.ISOCHORIC_I1,
        Operator.ISOCHORIC_I2,
        Operator.I4,
        Operator.I5,
        Operator.I8,
        Operator.DISPERSED_I4,
        Operator.DISPERSED_I5,
    )
    + _ADDITIONAL_BASIC_OPERATORS,
    MaterialProfile.COMPRESSIBLE_ISOTROPIC: _COMPRESSIBLE,
    MaterialProfile.COMPRESSIBLE_CUBIC: _COMPRESSIBLE
    + (Operator.CUBIC_J7, Operator.CUBIC_J8, Operator.CUBIC_J9),
}


def _number(value: float, name: str, *, minimum: float | None = None) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        raise ValueError(f"{name} must be a finite number.")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be at least {minimum}.")


def _integer(value: int, name: str, lower: int, upper: int | None = None) -> None:
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or value < lower
        or (upper is not None and value > upper)
    ):
        raise ValueError(f"{name} must be an integer between {lower} and {upper or 'infinity'}.")


@dataclass(frozen=True)
class DeformationRange:
    """Inclusive deformation interval for one validation loading family.

    Use stretch ratios for uniaxial, biaxial, planar and volumetric loading;
    use the dimensionless engineering shear parameter for the shear family.
    A degenerate interval (same minimum and maximum) is permitted. The class
    only validates ordering and finiteness; physical positivity for a specific
    mode is checked by ``ValidationRanges.validate()``.

    Args:
        min: Lower bound, inclusive. Non-shear stretch ranges must be positive.
        max: Upper bound, inclusive; must not be smaller than ``min``.

    Examples:
        >>> DeformationRange(1.0, 1.5)
        DeformationRange(min=1.0, max=1.5)
    """

    min: float
    max: float

    def __post_init__(self):
        _number(self.min, "range.min")
        _number(self.max, "range.max")
        if self.min > self.max:
            raise ValueError("Range minimum must not exceed maximum.")

    def as_dict(self) -> dict[str, float]:
        """Convert the interval to the lower-level Rust configuration format.

        Returns:
            A dictionary with finite numeric ``min`` and ``max`` keys.
        """
        return {"min": float(self.min), "max": float(self.max)}


@dataclass(frozen=True)
class ValidationRanges:
    """Configure the deformation families probed by physical validation.

    Supply exactly one interval or ``None`` for each loading family. ``None``
    skips the corresponding deformation probes. Undeformed reference-state
    checks remain enabled.

    Args:
        uniaxial: Stretch-ratio interval for uniaxial states or ``None``.
        biaxial: Stretch-ratio interval for biaxial states or ``None``.
        planar: Stretch-ratio interval for representative planar tension and compression states or ``None``.
        shear: Engineering shear interval (negative values permitted), or ``None``.
        volumetric: Volume-related stretch interval for **compressible** profiles;
            ``None`` by default. Incompressible profiles cannot enable it.

    Examples:
        >>> ranges = ValidationRanges(
        ...     uniaxial=DeformationRange(1.0, 2.0),
        ...     biaxial=None, planar=None,
        ...     shear=DeformationRange(0.0, 0.5),
        ... )
    """

    uniaxial: DeformationRange | None
    biaxial: DeformationRange | None
    planar: DeformationRange | None
    shear: DeformationRange | None
    volumetric: DeformationRange | None = None

    def validate(self, profile: MaterialProfile) -> None:
        """Check that the ranges are compatible with a material profile.

        Args:
            profile: Profile used to determine whether volumetric tests are allowed.

        Raises:
            ValueError: Volumetric loading is requested for an incompressible
                profile, or a stretch range includes nonpositive values.
        """
        if self.volumetric is not None and not profile.compressible:
            raise ValueError("Volumetric validation requires a compressible profile.")
        for mode, span in self.values().items():
            if span is not None and mode != "shear" and span.min <= 0:
                raise ValueError(f"{mode} requires positive stretches.")

    def values(self) -> dict[str, DeformationRange | None]:
        """Return every named loading family, including disabled entries.

        Returns:
            A mapping from mode names to intervals or ``None``; use it to inspect
            both enabled and disabled validation families.
        """
        return {
            mode: getattr(self, mode)
            for mode in ("uniaxial", "biaxial", "planar", "shear", "volumetric")
        }

    def as_rust(self) -> tuple[dict, list[str]]:
        """Serialize enabled intervals and disabled families for the Rust adapter.

        Returns:
            A pair ``(enabled_ranges, disabled_modes)``. Only non-``None``
            families occur in ``enabled_ranges``; disabled names are included
            separately so the Rust validator does not silently apply defaults.
        """
        return (
            {mode: span.as_dict() for mode, span in self.values().items() if span is not None},
            [mode for mode, span in self.values().items() if span is None],
        )


@dataclass(frozen=True)
class EdgeWeighting:
    """Emphasize the beginning and end of each measured curve.

    This optional weighting layer is disabled by default in MaterialRegressor.
    Constructing EdgeWeighting() explicitly enables its head/tail treatment. Fractions describe the share of observations at each
    end of every ``(TestType, Tag)`` curve, in input order. Multipliers apply
    to those observations. Overlapping end regions compound multiplicatively;
    the second weighting layer is applied using ``GroupWeighting``.

    Args:
        head_fraction: Fraction of samples at the beginning; from 0 to 1.
            Default: 0.05 (the first 5%).
        head_multiplier: Nonnegative multiplier for the beginning, default 5.
        tail_fraction: Fraction of samples at the end; from 0 to 1.
            Default: 0.05 (the last 5%).
        tail_multiplier: Nonnegative multiplier for the end, default 5.

    Examples:
        >>> EdgeWeighting(head_fraction=0.1, head_multiplier=3.0)
        EdgeWeighting(head_fraction=0.1, head_multiplier=3.0, tail_fraction=0.05, tail_multiplier=5.0)
    """

    head_fraction: float = 0.05
    head_multiplier: float = 5.0
    tail_fraction: float = 0.05
    tail_multiplier: float = 5.0

    def __post_init__(self):
        for name in ("head_fraction", "tail_fraction"):
            x = getattr(self, name)
            _number(x, name, minimum=0)
            if x > 1:
                raise ValueError(f"{name} must not exceed 1.")
        for name in ("head_multiplier", "tail_multiplier"):
            _number(getattr(self, name), name, minimum=0)


@dataclass(frozen=True)
class GroupWeighting:
    """Adjust the relative importance of loading families or measurement tags.

    This optional grouping layer multiplies any explicitly enabled
    ``EdgeWeighting`` mask. For explicit weights, a row's multiplier is
    ``mode_weights[mode] * tag_weights[tag]``, with the ``(mode, tag)`` key
    taking priority over a plain tag key. Missing keys imply a multiplier of 1.
    Nonexistent tag keys are rejected when data are loaded.

    Alternatively, ``balance_tags=True`` computes normalized per-row weights
    inversely proportional to the group sample count and the squared measured
    stress range. A small range floor prevents singular factors. This reduces
    the tendency of high-amplitude curves to dominate a multi-tag fit.

    Args:
        mode_weights: Nonnegative multipliers keyed by ``uniaxial``, ``biaxial``,
            ``planar``, ``shear`` or ``volumetric``. Defaults to an empty mapping.
        tag_weights: Nonnegative multipliers keyed by the CSV tag text or an
            explicit ``(TestType, Tag)`` pair; defaults to an empty mapping.
        balance_tags: Equalize each group's influence instead of supplying
            explicit mode/tag multipliers. Defaults to ``False`` and cannot
            be combined with nonempty ``mode_weights`` or ``tag_weights``.

    Examples:
        >>> GroupWeighting(mode_weights={"biaxial": 2.0},
        ...                tag_weights={("shear", "fs"): 0.5})
        GroupWeighting(mode_weights={'biaxial': 2.0}, tag_weights={('shear', 'fs'): 0.5}, balance_tags=False)
        >>> GroupWeighting(balance_tags=True)
        GroupWeighting(mode_weights={}, tag_weights={}, balance_tags=True)
    """

    mode_weights: Mapping[str, float] = field(default_factory=dict)
    tag_weights: Mapping[str | tuple[str, str], float] = field(default_factory=dict)
    balance_tags: bool = False

    def __post_init__(self):
        if self.balance_tags and (self.mode_weights or self.tag_weights):
            raise ValueError("balance_tags cannot be combined with explicit group weights.")
        for mode, value in self.mode_weights.items():
            if mode not in MEASUREMENT_MODES:
                raise ValueError(f"Unknown weighted mode: {mode}")
            _number(value, f"mode_weights[{mode}]", minimum=0)
        for tag, value in self.tag_weights.items():
            if not isinstance(tag, str) and not (
                isinstance(tag, tuple) and len(tag) == 2 and all(isinstance(x, str) for x in tag)
            ):
                raise ValueError("Tag weight keys must be strings or (mode, tag) pairs.")
            _number(value, f"tag_weights[{tag!r}]", minimum=0)


@dataclass(frozen=True)
class StrongEllipticityCheck:
    """Optional Rust sampled Legendre–Hadamard curvature test.

    ``step`` is the dimensionless central-difference perturbation (not a
    deformation range). Tested in Rust during candidate admission and before
    returning final equations; no global stability proof is implied.
    """

    step: float = 0.04

    def __post_init__(self):
        _number(self.step, "strong_ellipticity.step")
        if not 0.005 <= self.step <= 0.15:
            raise ValueError("strong_ellipticity.step must be in [0.005, 0.15].")


@dataclass(frozen=True)
class SearchPhysicsChecks:
    """Optional *Rust search-time* physical admission checks.

    Mandatory numerical guards and reference-stress checks cannot be disabled.
    ``strong_ellipticity=None`` disables extra rank-one curvature checks;
    ``reference_stability=False`` disables the reference tangent PSD check.
    These switches affect search admission and final Rust acceptance, not
    Python's independent post-search audits.
    """

    strong_ellipticity: StrongEllipticityCheck | None = None
    reference_stability: bool = False

    def __post_init__(self):
        if self.strong_ellipticity is not None and not isinstance(
            self.strong_ellipticity, StrongEllipticityCheck
        ):
            raise TypeError("strong_ellipticity must be StrongEllipticityCheck or None.")
        if type(self.reference_stability) is not bool:
            raise TypeError("reference_stability must be bool.")


@dataclass(frozen=True)
class FEChecks:
    """Choose which optional finite-element smoke tests to run.

    FEM tests run **after** Rust discovery and independent Python float64
    checking. A successful solve indicates numerical completion of the
    selected scenarios only. It is not a mesh-convergence study, a global
    stability proof, or industrial material qualification. The supported FE
    loading families are uniaxial, biaxial and shear; disabled or trivial
    loading intervals may cause a check to be skipped.

    Args:
        kinematic: Run loading-case simulations; default ``True``.
        robustness: Repeat a representative case with different FE meshes and
            increment counts; default ``True``.

    Raises:
        ValueError: All four switches are ``False``. Use
            ``PostSearchChecks(fe=None)`` to disable all FE checks.
    """

    kinematic: bool = True
    robustness: bool = True
    benchmark: bool = False  # additional affine patch checks
    convergence: bool = False  # nonhomogeneous/free-DOF two-mesh comparison

    def __post_init__(self):
        if any(
            type(k) is not bool
            for k in (self.kinematic, self.robustness, self.benchmark, self.convergence)
        ):
            raise TypeError("FEM check switches must be bool")
        if not any((self.kinematic, self.robustness, self.benchmark, self.convergence)):
            raise ValueError("At least one FEM check must be enabled.")


@dataclass(frozen=True)
class SearchConfig:
    """Override the evolutionary search's built-in Rust W preset.

    All fields have defaults matching the existing W-search configuration.
    This object is only used by ``MaterialRegressor.advanced()``; the normal
    constructor uses profile defaults. Custom operators modify the profile's
    preset instead of replacing it: ``(preset + additions) - exclusions``.
    **Exclusions always win**, even if the same operator is also added.

    Args:
        parsimony_penalty: Nonnegative expression-size regularization factor,
            **scaled by the variance of target stress values** in Rust.
            Default ``5e-6``. Not in the original dimensional stress unit.
        island_size: Number of evolving individuals in each island; 8–100000.
            Default ``1000``.
        num_islands: Number of parallel evolutionary islands, 1–256;
            default ``16``. Also controls the number of Rayon island tasks,
            but does not guarantee an equal number of OS threads.
        max_tree_size: Maximum allowable expression-tree size; 5–256,
            default ``64``.
        mutation_max_depth: Limit for generated mutation subtree depth, 1–12
            and no greater than ``max_tree_size``; default ``6``.
        stagnation_threshold: Number of generations without improvement used
            in diversification/stagnation handling; 1–1000000, default ``200``.
            A complete island reset can occur after four times this threshold.
        tournament_size: Number of individuals sampled for tournament
            selection; 2–64 and at most ``island_size``; default ``3``.
        opt_iterations: Maximum iterations of **L-BFGS during evolutionary
            search**, 1–100000; default ``24``. This does not configure the
            separate final coefficient refinement.
        opt_prob: Probability of applying evolutionary L-BFGS, between 0 and
            1 inclusive; default ``0.05``. Does not affect final refinement.
        subset_size: Sample count of the working training subset; ``None``
            selects the full dataset. Otherwise at least 8 and divisible by 8
            for SIMD evaluation; default ``256``.
        mini_batch_size: Mini-batch size for fitting/evaluation; at least 8,
            at most 10000000, divisible by 8; default ``32``.
        add_operators: Tuple of ``Operator`` members to enable in
            addition to the chosen material preset; default empty tuple.
        exclude_operators: Tuple of ``Operator`` members to disable,
            including members of the preset or additions; default empty tuple.

    Examples:
        >>> config = SearchConfig(
        ...     num_islands=8, subset_size=512,
        ...     add_operators=(Operator.I4,),
        ...     exclude_operators=(Operator.DIVIDE,),
        ... )
        >>> Operator.DIVIDE in config.resolve_operators(MaterialProfile.INCOMPRESSIBLE_ISOTROPIC)
        False

    Note:
        The configured sizes are validated before search. A subset or mini-
        batch larger than the CSV row count additionally produces a warning
        when the dataset is read.
    """

    parsimony_penalty: float = 0.000005
    island_size: int = 1000
    num_islands: int = 16
    max_tree_size: int = 64
    mutation_max_depth: int = 6
    stagnation_threshold: int = 200
    tournament_size: int = 3
    opt_iterations: int = 24
    opt_prob: float = 0.05
    subset_size: int | None = 256
    mini_batch_size: int = 32
    add_operators: tuple[Operator, ...] = ()
    exclude_operators: tuple[Operator, ...] = ()

    def __post_init__(self):
        _number(self.parsimony_penalty, "parsimony_penalty", minimum=0)
        for field_name, low, high in (
            ("island_size", 8, 100000),
            ("num_islands", 1, 256),
            ("max_tree_size", 5, 256),
            ("mutation_max_depth", 1, 12),
            ("stagnation_threshold", 1, 1000000),
            ("tournament_size", 2, 64),
            ("opt_iterations", 1, 100000),
            ("mini_batch_size", 8, 10000000),
        ):
            _integer(getattr(self, field_name), field_name, low, high)
        if self.mutation_max_depth > self.max_tree_size:
            raise ValueError("mutation_max_depth must not exceed max_tree_size.")
        if self.tournament_size > self.island_size:
            raise ValueError("tournament_size must not exceed island_size.")
        _number(self.opt_prob, "opt_prob", minimum=0)
        if self.opt_prob > 1:
            raise ValueError("opt_prob must be between 0 and 1.")
        if self.subset_size is not None:
            _integer(self.subset_size, "subset_size", 8)
        for name in ("subset_size", "mini_batch_size"):
            value = getattr(self, name)
            if value is not None and value % 8:
                raise ValueError(f"{name} must be divisible by 8 for SIMD batching.")
        if any(
            not isinstance(op, Operator) for op in (*self.add_operators, *self.exclude_operators)
        ):
            raise TypeError("Operators must be members of the Operator enum.")
        if not isinstance(self.add_operators, tuple) or not isinstance(
            self.exclude_operators, tuple
        ):
            raise TypeError("Operator collections must be tuples.")

    def resolve_operators(self, profile: MaterialProfile) -> tuple[Operator, ...]:
        # Exclusion wins, including operators explicitly added.
        """Compute the final instruction set for a chosen material profile.

        Args:
            profile: Material profile defining the initial W-preset instructions.

        Returns:
            A de-duplicated tuple in preset/addition order, excluding everything
            listed in ``exclude_operators``. This function does not modify the
            preset or the configuration object.

        Examples:
            >>> cfg = SearchConfig(add_operators=(Operator.I4,),
            ...                    exclude_operators=(Operator.DIVIDE, Operator.I4))
            >>> Operator.I4 in cfg.resolve_operators(MaterialProfile.INCOMPRESSIBLE_ISOTROPIC)
            False
        """
        excluded = set(self.exclude_operators)
        return tuple(
            dict.fromkeys(
                op for op in (*PRESET_OPERATORS[profile], *self.add_operators) if op not in excluded
            )
        )
