# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Public material-discovery interface."""

from __future__ import annotations

import shutil
import signal
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from pathlib import Path
from queue import Empty
from threading import current_thread, main_thread
from time import monotonic

import numpy as np
import platform
import ctypes

from rend.config import (
    DeformationRange,
    EdgeWeighting,
    FEChecks,
    SearchPhysicsChecks,
    GroupWeighting,
    MaterialProfile,
    SearchConfig,
    StressUnit,
    ValidationRanges,
    _ADDITIONAL_BASIC_OPERATORS,
)
from rend.console import Logger, collect_model_warnings
from rend.model import MaterialModel
from rend.regressor import SymbolicRegressor
from rend.report import write_report
from rend.constitutive import ConstitutiveChecks, ConstitutiveVerifier


@contextmanager
def _interruption_signals():
    interrupted = False
    in_gui = False
    pending = False

    def interrupt(signum, frame):
        nonlocal interrupted, pending
        if not interrupted:
            interrupted = True
            if in_gui:
                pending = True
            else:
                raise KeyboardInterrupt

    @contextmanager
    def gui_events():
        # GUI toolkits can consume and print exceptions from callbacks.
        nonlocal in_gui, pending
        in_gui = True
        try:
            yield
        finally:
            in_gui = False
            if pending:
                pending = False
                raise KeyboardInterrupt

    with ExitStack() as restore:
        if current_thread() is main_thread():
            signals = [signal.SIGINT, signal.SIGTERM]
            if hasattr(signal, "SIGBREAK"):
                signals.append(signal.SIGBREAK)
            for signum in signals:
                previous = signal.getsignal(signum)
                if previous in (signal.SIG_DFL, signal.default_int_handler):
                    restore.callback(signal.signal, signum, previous)
                    signal.signal(signum, interrupt)
        yield gui_events


@dataclass(frozen=True)
class PostSearchChecks:
    """Optional post-Rust verification only (mandatory float64 and applicability scan remain).

    Set ``constitutive`` to a ``ConstitutiveChecks`` object and/or ``fe`` to
    ``FEChecks``. ``None`` skips the optional group. There are no implicit FEM
    or constitutive checks.
    """

    constitutive: ConstitutiveChecks | None = None
    fe: FEChecks | None = None

    def __post_init__(self):
        if self.constitutive is not None and not isinstance(self.constitutive, ConstitutiveChecks):
            raise TypeError("post_search_checks.constitutive must be ConstitutiveChecks or None.")
        if self.fe is not None and not isinstance(self.fe, FEChecks):
            raise TypeError("post_search_checks.fe must be FEChecks or None.")


@dataclass(frozen=True)
class DiscoveryResult:
    """Result of a single material-discovery run.

    The Pareto front is preserved even when a post-search Python or FEM
    check fails. A check's ``None`` status indicates **not executed**, not
    rejected. Rust-rejected candidates never appear in this result. The
    result is immutable, but returned ``MaterialModel`` objects contain their
    individual diagnostic fields.

    Args:
        models: All Pareto models returned by Rust and parsed in Python,
            including failed or untested post-search checks. Empty on errors.
        report_path: Path to the generated HTML report, or ``None`` if the
            run terminated before a report could be generated.
        elapsed_seconds: Wall-clock duration of the complete run, in seconds.
        error: A captured orchestration error as readable text, or ``None``.
        cancelled: True when the run was interrupted. In this case the result
            has no models, report path or execution error.

    Examples:
        >>> # result = regressor.run()
        >>> # if result.error is None:
        >>> #     print(result.report_path, len(result.models))
    """

    models: tuple[MaterialModel, ...]
    report_path: Path | None
    elapsed_seconds: float
    error: str | None = None
    rejected_models: tuple[dict, ...] = ()  # Rust final-validator Pareto rejections only
    cancelled: bool = False


class MaterialRegressor:
    """Discover symbolic hyperelastic strain-energy equations from measured data.

    ``MaterialRegressor`` is Rend's main public entry point. Construct it
    with typed physical settings, then call ``run()``. It checks the CSV,
    invokes the Rust discovery engine, optionally evaluates the resulting
    models with FEM and Python float64 checks, and writes a timestamped
    scientific HTML report. Each call runs with an isolated configuration.

    Select the ordinary constructor for profile defaults. Use
    ``advanced()`` with ``SearchConfig`` to override evolutionary
    parameters and the active operator set.

    Note:
        ``target_mse`` is an internally **variance-scaled search stopping
        criterion**, not a promise about the dimensional MSE shown for the
        discovered models. ``stress_unit`` labels the actual stress units of
        the CSV: Rend does **not** convert input stress values.

    Examples:
        >>> from rend import (MaterialRegressor, MaterialProfile, StressUnit,
        ...                   ValidationRanges, DeformationRange, SearchPhysicsChecks,
        ...                   StrongEllipticityCheck)
        >>> regressor = MaterialRegressor(
        ...     csv_path="measurements.csv",
        ...     profile=MaterialProfile.INCOMPRESSIBLE_ISOTROPIC,
        ...     max_generations=500,
        ...     target_mse=1e-3,
        ...     validation_ranges=ValidationRanges(
        ...         uniaxial=DeformationRange(1.0, 2.0),
        ...         biaxial=None, planar=None, shear=None,
        ...     ),
        ...     search_checks=SearchPhysicsChecks(
        ...         strong_ellipticity=StrongEllipticityCheck(step=0.04),
        ...         reference_stability=True),
        ...     stress_unit=StressUnit.MPA,
        ... )
        >>> # result = regressor.run()

    See Also:
        The CSV input specification documents supported columns and tags.
    """

    def __init__(
        self,
        *,
        csv_path: str | Path,
        profile: MaterialProfile,
        max_generations: int,
        target_mse: float,
        validation_ranges: ValidationRanges,
        stress_unit: StressUnit,
        search_checks: SearchPhysicsChecks | None = None,
        post_search_checks: PostSearchChecks | None = None,
        verbose: bool = False,
        live_plot: bool = False,
        material_directions: tuple[tuple[float, float, float], ...] = (),
        name: str = "unnamed",
        edge_weighting: EdgeWeighting | None = None,
        group_weighting: GroupWeighting | None = None,
        _search: SearchConfig | None = None,
        export_json: bool = False,
        export_uhyper: bool = False,
        export_calculix_umat: bool = False,
    ):
        """Configure one reproducible material-model discovery run.

        The initial settings are validated at construction time. Existence and
        physical consistency of the CSV rows are checked when ``run()`` is
        invoked. Mandatory arguments have **no hidden defaults**.

        Args:
            csv_path: Path to a CSV file with ``TestType``, ``Tag``, numbered
                stretch columns and numbered stress columns. Paths are resolved
                to absolute locations at construction.
            profile: One of five ``MaterialProfile`` values. Determines
                material symmetry, compressibility and the Rust W operator preset.
            max_generations: Positive upper limit of evolutionary generations.
                Search may finish earlier if the stopping criterion is reached.
            target_mse: Positive, internally **target-variance-scaled** early-stop
                threshold; it is not the dimensional MSE displayed in the report.
            validation_ranges: ``ValidationRanges`` for physical screening;
                ``None`` per loading family skips that family's deformation probes.
                Reference-state checks still run.
            search_checks: Optional Rust search-time physics checks. ``None``
                disables extra strong-ellipticity and reference-tangent PSD
                checks; mandatory Rust guards remain active.
            post_search_checks: Optional independent Python constitutive and
                finite-element checks. Mandatory float64 and applicability scans
                still run for every reported model.
            stress_unit: Label of supplied CSV stress values; no conversion.
            verbose: Print periodic generation updates. Defaults to ``False``.
                Info, warnings, and errors are shown in either mode.
            live_plot: Display an interactive evolving plot while Rust runs;
                ``False`` by default. The final generation stays visible for
                30 seconds after the engine finishes.
            material_directions: Unit reference material directions. One to three
                fiber axes for anisotropic/dispersive profiles; exactly three
                orthogonal *lattice axes* for cubic symmetry. Empty for isotropy.
            name: User-facing run label for logs and reports.
            edge_weighting: None (default) means no head/tail weighting;
                explicitly supply EdgeWeighting() to enable it.
            group_weighting: Optional ``GroupWeighting`` to scale modes/tags
                or balance tag contributions; combined with endpoint weighting.
            export_json: Write the solver-neutral material interchange.
            export_uhyper: Generate Abaqus UHYPER source for supported models.
            export_calculix_umat: Generate CalculiX ABAQUSNL source for supported models.

        Raises:
            TypeError: A typed enum/configuration parameter has the wrong type.
            ValueError: Configuration limits, symmetry or required settings are
                invalid. These constructor errors are logged and re-raised.
        """
        self.log = Logger(verbose)
        try:
            self._init_config(
                csv_path=csv_path,
                profile=profile,
                max_generations=max_generations,
                target_mse=target_mse,
                validation_ranges=validation_ranges,
                search_checks=search_checks,
                post_search_checks=post_search_checks,
                stress_unit=stress_unit,
                verbose=verbose,
                live_plot=live_plot,
                material_directions=material_directions,
                name=name,
                edge_weighting=edge_weighting,
                group_weighting=group_weighting,
                search=_search,
                export_json=export_json,
                export_uhyper=export_uhyper,
                export_calculix_umat=export_calculix_umat,
            )
        except Exception as exc:
            self.log.error(exc)
            raise

    @classmethod
    def advanced(cls, *, search: SearchConfig, **kwargs) -> "MaterialRegressor":
        """Construct a regressor with explicit search-algorithm overrides.

        This entry point sends ``SearchConfig`` parameters and operator
        overrides to the Rust strain-energy search.

        Args:
            search: Search overrides supplied as a validated ``SearchConfig``.
            **kwargs (object): Additional keyword arguments for the
                ``MaterialRegressor`` constructor.

        Returns:
            A configured ``MaterialRegressor``. Call ``run()`` to execute.

        Raises:
            TypeError: ``search`` is not a ``SearchConfig`` object, or constructor
                keyword arguments have incompatible types.

        Examples:
            >>> from rend import SearchConfig, Operator
            >>> # regressor = MaterialRegressor.advanced(
            >>> #     search=SearchConfig(num_islands=8,
            >>> #                         exclude_operators=(Operator.DIVIDE,)),
            >>> #     csv_path="measurements.csv", profile=..., ...)
        """
        if not isinstance(search, SearchConfig):
            raise TypeError("search must be a SearchConfig instance.")
        return cls(_search=search, **kwargs)

    def _init_config(
        self,
        *,
        csv_path,
        profile,
        max_generations,
        target_mse,
        validation_ranges,
        search_checks,
        post_search_checks,
        stress_unit,
        verbose,
        live_plot,
        material_directions,
        name,
        edge_weighting,
        group_weighting,
        search,
        export_json,
        export_uhyper,
        export_calculix_umat,
    ):
        from .config import _integer, _number

        if not isinstance(profile, MaterialProfile):
            raise TypeError("profile must be a MaterialProfile member.")
        if not isinstance(stress_unit, StressUnit):
            raise TypeError("stress_unit must be a StressUnit member.")
        if not isinstance(validation_ranges, ValidationRanges):
            raise TypeError("validation_ranges must be ValidationRanges.")
        validation_ranges.validate(profile)
        _integer(max_generations, "max_generations", 1)
        _number(target_mse, "target_mse", minimum=0)
        if target_mse == 0:
            raise ValueError("target_mse must be positive.")
        if search_checks is not None and not isinstance(search_checks, SearchPhysicsChecks):
            raise TypeError("search_checks must be SearchPhysicsChecks or None.")
        if post_search_checks is not None and not isinstance(post_search_checks, PostSearchChecks):
            raise TypeError("post_search_checks must be PostSearchChecks or None.")
        self.search_checks = search_checks or SearchPhysicsChecks()
        self.post_search_checks = post_search_checks or PostSearchChecks()
        for key, val in (("verbose", verbose), ("live_plot", live_plot)):
            if type(val) is not bool:
                raise TypeError(f"{key} must be a bool.")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("name must not be empty.")
        if not isinstance(material_directions, (tuple, list)):
            raise TypeError("material_directions must be a tuple or list of vectors.")
        if profile.anisotropic and not material_directions:
            raise ValueError(f"{profile.value} requires material_directions.")
        if profile == MaterialProfile.COMPRESSIBLE_CUBIC and len(material_directions) != 3:
            raise ValueError("Cubic symmetry requires three orthogonal material directions.")
        if len(material_directions) > 3:
            raise ValueError("At most three material directions are supported.")
        for v in material_directions:
            if len(v) != 3:
                raise ValueError("Every material direction must have three components.")
            if not np.isfinite(v).all() or abs(np.linalg.norm(v) - 1) > 0.01:
                raise ValueError("Material directions must have unit length (tolerance 0.01).")
        if profile == MaterialProfile.COMPRESSIBLE_CUBIC:
            # 24 cubic SO(3) transformations require an orthonormal frame,
            # not merely vectors that are close within 1 percent.
            basis = np.asarray(material_directions, dtype=float)
            if not np.allclose(basis @ basis.T, np.eye(3), atol=1e-6, rtol=0):
                raise ValueError("Cubic material directions must form an orthonormal frame (1e-6).")
        if not profile.anisotropic and material_directions:
            raise ValueError("Isotropic profiles must not specify material_directions.")
        self.csv_path = Path(csv_path).expanduser().resolve()
        self.profile = profile
        self.ranges = validation_ranges
        self.stress_unit = stress_unit
        self.fibers = tuple(tuple(float(x) for x in row) for row in material_directions)
        self.edge_weighting = edge_weighting
        self.group_weighting = group_weighting
        if (
            self.edge_weighting is not None and not isinstance(self.edge_weighting, EdgeWeighting)
        ) or (
            self.group_weighting is not None
            and not isinstance(self.group_weighting, GroupWeighting)
        ):
            raise TypeError("Weighting arguments must be their typed configuration objects.")
        self.search = search
        for key, value in (
            ("export_json", export_json),
            ("export_uhyper", export_uhyper),
            ("export_calculix_umat", export_calculix_umat),
        ):
            if type(value) is not bool:
                raise TypeError(f"{key} must be bool")
        self.constitutive_checks = self.post_search_checks.constitutive
        self.fe = self.post_search_checks.fe
        self.export_json = export_json
        self.export_uhyper = export_uhyper
        self.export_calculix_umat = export_calculix_umat
        self.name = name
        self.request = {
            "is_compressible": profile.compressible,
            "generations": max_generations,
            "target_mse": float(target_mse),
            "profile": profile.value,
            "verbose": verbose,
            "live_plot": live_plot,
            "fiber_directions": [list(v) for v in self.fibers],
            "check_strong_ellipticity": self.search_checks.strong_ellipticity is not None,
            "check_reference_stability": self.search_checks.reference_stability,
            "validation_ellipticity_step": (
                self.search_checks.strong_ellipticity.step
                if self.search_checks.strong_ellipticity is not None
                else 0.04
            ),
            "stress_unit": stress_unit.value,
            "weight_head_pct": self.edge_weighting.head_fraction if self.edge_weighting else 0.0,
            "weight_head_mult": self.edge_weighting.head_multiplier if self.edge_weighting else 1.0,
            "weight_tail_pct": self.edge_weighting.tail_fraction if self.edge_weighting else 0.0,
            "weight_tail_mult": self.edge_weighting.tail_multiplier if self.edge_weighting else 1.0,
        }
        ranges, disabled = self.ranges.as_rust()
        self.request["validation_ranges"] = ranges
        self.request["disabled_validation_modes"] = disabled
        # Required by the Rust request schema; per-mode validation_ranges take precedence.
        self.request.update(
            validation_lambda_min=0.8, validation_lambda_max=1.5, validation_gamma_max=0.5
        )
        if search is not None:
            for field in (
                "parsimony_penalty",
                "island_size",
                "num_islands",
                "max_tree_size",
                "mutation_max_depth",
                "stagnation_threshold",
                "tournament_size",
                "opt_iterations",
                "opt_prob",
                "subset_size",
                "mini_batch_size",
            ):
                self.request[field] = getattr(search, field)
            self.request["use_full_dataset"] = search.subset_size is None
            self.request["exclude_operators"] = [op.value for op in search.exclude_operators]
            if not search.resolve_operators(profile):
                raise ValueError("Operator configuration would result in an empty instruction set.")
        if profile.compressible:
            # The bundled Rust presets still include the removed instruction.
            self.request.setdefault("exclude_operators", []).append("Solid:InvariantI3")
        add_operators = search.add_operators if search is not None else ()
        if profile == MaterialProfile.INCOMPRESSIBLE_ANISOTROPIC_DISPERSIVE:
            # The bundled Rust preset needs these operators supplied explicitly.
            add_operators = tuple(dict.fromkeys((*_ADDITIONAL_BASIC_OPERATORS, *add_operators)))
        if search is not None or add_operators:
            self.request["add_operators"] = [op.value for op in add_operators]
        if all(x is None for x in self.ranges.values().values()):
            self.log.warning(
                "All deformation families are disabled; only reference-state screening remains."
            )

    def _weighted_rows(self, data):
        group_config = self.group_weighting or GroupWeighting()
        groups = defaultdict(list)
        for idx, row in enumerate(data):
            groups[(row["test_type"], row["tag"])].append(idx)
        explicit = set(group_config.tag_weights)
        missing = {
            tag for tag in explicit if not any(tag == key[1] or tag == key for key in groups)
        }
        if missing:
            raise ValueError(
                f"Tag weights reference missing dataset groups: {sorted(map(str, missing))}"
            )
        weights = np.ones(len(data), dtype=float)
        if group_config.balance_tags:
            spreads = {}
            for key, ids in groups.items():
                values = [s for i in ids for s in data[i]["stresses"]]
                spreads[key] = float(np.ptp(values))
            reference = max(np.median([x for x in spreads.values() if x > 0] or [1.0]), 1e-8)
            for key, ids in groups.items():
                effective = max(spreads[key], 0.05 * reference)
                multiplier = 1 / (len(ids) * effective**2)
                for i in ids:
                    weights[i] = multiplier
            weights /= weights.mean()
            if weights.max() / max(weights.min(), 1e-15) > 1e4:
                self.log.warning(
                    "Tag equalization yields a weight ratio above 10,000; inspect group stress spans."
                )
        else:
            for (mode, tag), ids in groups.items():
                multiplier = group_config.mode_weights.get(
                    mode, 1.0
                ) * group_config.tag_weights.get(
                    (mode, tag), group_config.tag_weights.get(tag, 1.0)
                )
                weights[ids] = multiplier
        if not np.any(weights):
            raise ValueError("The combined group weighting mask contains no positive samples.")
        return [dict(row, weight=float(w)) for row, w in zip(data, weights)]

    def run(self) -> DiscoveryResult:
        """Execute the discovery pipeline and write its HTML report.

        Stages: CSV preflight and group-weight preparation; Rust evolutionary
        search and its built-in screening; independent Python float64 checks;
        optional FEM checks; generation of a timestamped research report under
        ``results/<run-name>_<timestamp>/result.html``. The report includes equations that failed Python
        checks, and distinguishes rejected from untested checks.

        Progress and diagnostics use ``[info]``, ``[gen]``, ``[warning]`` and
        ``[error]`` prefixes. Exceptions during execution are caught and reported
        through ``DiscoveryResult`` instead of surfacing as tracebacks.

        Returns:
            A ``DiscoveryResult`` containing all parsed Pareto models,
            elapsed time, a report path if produced, and any execution error.
            Check ``result.cancelled`` and ``result.error`` before consuming
            ``result.models``.

        Examples:
            >>> # result = regressor.run()
            >>> # if result.error:
            >>> #     print(result.error)
            >>> # else:
            >>> #     for model in result.models[:5]:
            >>> #         print(model.mse, model.as_string)
        """
        started = monotonic()
        with _interruption_signals() as gui_events:
            try:
                with self.log.collect_warnings():
                    return self._run(started, gui_events)
            except KeyboardInterrupt:
                return DiscoveryResult((), None, monotonic() - started, cancelled=True)
            except Exception as exc:
                self.log.error(exc)
                return DiscoveryResult(
                    (), None, monotonic() - started, error=f"{type(exc).__name__}: {exc}"
                )

    def _run(self, started, gui_events):
        with KeepSystemAwake():
            from .input_validation import validate_csv
            from .plot import MultiPlotter

            self.log.info(f"Starting material discovery: {self.name} ({self.profile.value})")
            with self.log.collect_warnings():
                data = validate_csv(
                    self.csv_path,
                    profile=self.profile.value,
                    is_compressible=self.profile.compressible,
                    config=self.request,
                    stress_unit=self.stress_unit.value,
                )
            if self.search:
                if self.search.subset_size and self.search.subset_size > len(data):
                    self.log.warning(
                        f"subset_size={self.search.subset_size} exceeds {len(data)} rows; Rust will resample."
                    )
                if self.search.mini_batch_size > len(data):
                    self.log.warning(
                        "mini_batch_size exceeds the input size; Rust may resample data."
                    )
            self.log.info(
                f"Validated {len(data)} measurements in {len(set((r['test_type'], r['tag']) for r in data))} curves."
            )
            rows = self._weighted_rows(data)
            plotter = MultiPlotter(
                self.profile.compressible,
                data,
                self.fibers,
                stress_unit=self.stress_unit.value,
                gui_events=gui_events,
            )
            try:
                raw_models, raw_rejected = self._search_models(rows, plotter)
                if self.request["live_plot"] and plotter.fig is not None:
                    self.log.info("Displaying the final live generation for 5 seconds.")
                    plotter.finish_live(5)
            finally:
                if plotter.fig is not None:
                    plotter.finish_live(0)
            models = []
            for entry in raw_models:
                try:
                    model = MaterialModel(
                        entry["equation"],
                        entry["complexity"],
                        entry["clear_mse"],
                        entry.get("latex", ""),
                        entry.get("model_type", "W"),
                    )
                    models.append(model)
                except Exception as exc:
                    self.log.warning(f"Could not interpret Rust model: {exc}")
            models.sort(key=lambda m: m.mse)
            if not models:
                self.log.warning(
                    "The search returned no usable equations. See the HTML report for any rejected candidates."
                )
            elif raw_rejected:
                self.log.info(
                    f"Final screening retained {len(models)} Pareto equations and rejected "
                    f"{len(raw_rejected)} candidates. The HTML report lists the rejection reasons."
                )
            else:
                self.log.info(f"Final screening retained {len(models)} Pareto equations.")
            self._validate_models(models, data)
            self._map_validity_domains(models, data)
            path = self._write_run_report(started, models, plotter, raw_rejected)
            self.log.info(f"Report written: {path}")
            self.log.info(
                f"Completed in {monotonic() - started:.1f} s. Pareto equations: {len(models)}."
            )
            for index, model in enumerate(sorted(models, key=lambda m: m.mse)[:5], 1):
                self.log.info(f"Top {index}: MSE={model.mse:.6g}; {model.as_string}")
            return DiscoveryResult(
                tuple(models), path, monotonic() - started, rejected_models=tuple(raw_rejected)
            )

    def _search_models(self, rows, plotter):
        self.log.info(
            f"Searching for equations for up to {self.request['generations']} generations."
        )
        raw_models = []
        raw_rejected = []
        with SymbolicRegressor().events(rows, self.request) as events:
            while True:
                try:
                    msg = events.get(timeout=0.05)
                except Empty:
                    if self.request["live_plot"]:
                        plotter.pump_events()
                    continue
                if msg is None:
                    break
                if isinstance(msg, Exception):
                    raise msg
                match msg["type"]:
                    case "verbose":
                        self.log.generation(msg["g"], msg["mse"], msg["equation"])
                    case "live_plot" if self.request["live_plot"]:
                        try:
                            transient = MaterialModel(
                                msg["equation"], 0, msg["mse"], msg.get("latex", "")
                            )
                            if transient.get_numpy_function() is not None:
                                plotter.update_live(
                                    msg["g"], msg["mse"], msg.get("latex", ""), transient
                                )
                        except Exception as exc:
                            self.log.warning(
                                f"Live plot update skipped: {type(exc).__name__}: {exc}"
                            )
                    case "log":
                        self.log.info(msg["msg"])
                    case "stderr":
                        for line in msg["msg"].splitlines():
                            if line.startswith("RSR search-stage diagnostics:"):
                                self.log.info(line)
                            else:
                                self.log.warning(line)
                    case "final":
                        raw_models = msg["pareto_front"]
                        raw_rejected = msg.get("rejected", [])
                    case _:
                        self.log.warning(f"Unknown Rust message: {msg['type']}")
        return raw_models, raw_rejected

    def _write_run_report(self, started, models, plotter, raw_rejected):
        from .report import create_run_directory

        output_dir = create_run_directory(self.name)
        try:
            self._export_materials(models, output_dir)
            if models:
                failures = sum(model.audit_status is False for model in models)
                if failures:
                    self.log.warning(
                        f"Independent numerical checks failed for {failures} of {len(models)} equations. "
                        "See the HTML report for details."
                    )
                else:
                    self.log.info("All equations passed the independent float64 audit.")
            self.log.info("Generating the HTML research report.")
            report_config = dict(self.request)
            report_config["_weighting_summary"] = (
                "Endpoint weights: none"
                if self.edge_weighting is None
                else f"Endpoint weights: {self.edge_weighting}"
            ) + (
                "; group weights: none"
                if self.group_weighting is None
                or (
                    not self.group_weighting.balance_tags
                    and not self.group_weighting.mode_weights
                    and not self.group_weighting.tag_weights
                )
                else f"; group weights: {self.group_weighting}"
            )
            return write_report(
                name=self.name,
                profile=self.profile,
                config=report_config,
                elapsed=monotonic() - started,
                models=models,
                plotter=plotter,
                output_dir=output_dir,
                rejected_models=raw_rejected,
            )
        except KeyboardInterrupt:
            shutil.rmtree(output_dir, ignore_errors=True)
            raise

    def _validate_models(self, models, data):
        from .f64_audit import Float64Auditor

        if not models:
            return
        observed = [abs(float(s)) for row in data for s in row["stresses"] if np.isfinite(s)]
        reference = max(float(np.percentile(observed, 75)), 1e-6) if observed else 1.0
        auditor = Float64Auditor(self.request, self.profile.compressible, self.fibers)
        self.log.info("Running independent float64 numerical checks.")
        for model in models:
            try:
                with collect_model_warnings(model.numerical_warnings):
                    status, reason = auditor.check(model, reference)
                model.audit_status = bool(status)
                model.audit_reason = reason
            except Exception as exc:
                model.audit_status = False
                model.audit_reason = f"{type(exc).__name__}: {exc}"

        if self.constitutive_checks:
            self.log.info("Running optional constitutive checks.")
            verifier = ConstitutiveVerifier(
                self.request,
                profile=self.profile,
                material_directions=self.fibers,
                stress_unit=self.stress_unit,
                checks=self.constitutive_checks,
            )
            for model in models:
                with collect_model_warnings(model.numerical_warnings):
                    model.constitutive_checks = verifier.verify(model)
        if self.fe:
            valid_fe_load = any(
                self.ranges.values()[mode] is not None
                and (
                    self.ranges.values()[mode].min != (0 if mode == "shear" else 1)
                    or self.ranges.values()[mode].max != (0 if mode == "shear" else 1)
                )
                for mode in ("uniaxial", "biaxial", "shear")
            )
            if (
                self.fe.benchmark
                and self.profile.compressible
                and self.ranges.volumetric is not None
            ):
                valid_fe_load = True
            if not valid_fe_load:
                self.log.info(
                    "FEM checks skipped because no supported load range has nonzero deformation."
                )
                return
            from .validation import Validator

            self.log.info("Running FEM numerical checks.")
            validator = Validator(
                is_compressible=self.profile.compressible,
                fiber_directions=self.fibers,
                stress_unit=self.stress_unit.value,
                profile=self.profile.value,
                reference_stress=reference,
                validation_ranges=self.request["validation_ranges"],
                disabled_validation_modes=self.request["disabled_validation_modes"],
                kinematic=self.fe.kinematic,
                robustness=self.fe.robustness,
                benchmark=self.fe.benchmark,
                convergence=self.fe.convergence,
            )
            for model in models:
                with collect_model_warnings(model.numerical_warnings):
                    validator.validate_pareto_front([model])

    def _map_validity_domains(self, models, data):
        """Post-search numerical applicability scan; separate from Rust screening."""
        if not models:
            return
        from .validity_domain import inspect_model

        observed = [abs(float(s)) for row in data for s in row["stresses"] if np.isfinite(s)]
        reference = max(float(np.percentile(observed, 75)), 1e-12) if observed else 1.0
        self.log.info("Scanning model-specific extrapolation and failure brackets.")
        for model in models:
            try:
                with collect_model_warnings(model.numerical_warnings):
                    model.validity_domain = inspect_model(
                        model,
                        profile=self.profile,
                        fibers=self.fibers,
                        reference_stress=reference,
                        original_ranges=self.request["validation_ranges"],
                    )
            except Exception as exc:
                model.validity_domain = {
                    "status": "unverified",
                    "paths": {},
                    "reason": f"{type(exc).__name__}: {exc}",
                }
                # Diagnostics are retained in model.validity_domain and HTML report.

    def _export_materials(self, models, output_dir):
        """Export each Pareto candidate; failures do not suppress the scientific report."""
        if not (self.export_json or self.export_uhyper or self.export_calculix_umat):
            return
        from .json_interchange import _decode_material_document
        from .material_export import _write_material_document, package_material
        from .solver_integration import UnsupportedMaterialExport
        from .solver_integration.calculix.abaqusnl import write_calculix_umat
        from .solver_integration.uhyper import (
            compile_fortran_syntax,
            verify_compiled_uhyper,
            write_abaqus_uhyper,
        )
        from .solver_integration.uhyper.deck import write_uhyper_manual_deck

        for index, model in enumerate(models, 1):
            stem = f"model_{index:03d}"
            material = None
            problem = None
            try:
                document = package_material(
                    model,
                    profile=self.profile,
                    material_directions=self.fibers,
                    stress_unit=self.stress_unit,
                    original_ranges=self.request["validation_ranges"],
                )
            except Exception as exc:
                problem = f"{type(exc).__name__}: {exc}"
                if self.export_json:
                    model.json_error = problem
            else:
                if self.export_json:
                    try:
                        model.json_path = _write_material_document(
                            document, output_dir / (stem + ".json")
                        )
                    except Exception as exc:
                        model.json_error = f"{type(exc).__name__}: {exc}"
                if self.export_uhyper or self.export_calculix_umat:
                    try:
                        material = _decode_material_document(document)
                    except UnsupportedMaterialExport as exc:
                        problem = f"Unsupported: {exc}"
                    except Exception as exc:
                        problem = f"{type(exc).__name__}: {exc}"

            if getattr(model, "json_error", None):
                self.log.warning(f"JSON export {stem}: {model.json_error}")
            if problem:
                if self.export_uhyper:
                    model.solver_compile_detail = problem
                    model.solver_compiles = None
                if self.export_calculix_umat:
                    model.calculix_export_detail = problem
                continue
            if self.export_uhyper:
                try:
                    model.solver_path = write_abaqus_uhyper(
                        material, output_dir / (stem + "_uhyper.f90"), profile=material.profile
                    )
                    model.solver_compiles, model.solver_compile_detail = compile_fortran_syntax(
                        model.solver_path
                    )
                    if model.solver_compiles:
                        model.solver_numerical_status, model.solver_numerical_detail = (
                            verify_compiled_uhyper(material, model.solver_path)
                        )
                    model.abaqus_deck_path, model.abaqus_manifest_path = write_uhyper_manual_deck(
                        material,
                        model.solver_path,
                        output_dir / (stem + "_abaqus.inp"),
                        profile=material.profile,
                    )
                except UnsupportedMaterialExport as exc:
                    model.solver_compile_detail = f"Unsupported: {exc}"
                    model.solver_compiles = None
                except Exception as exc:
                    model.solver_compile_detail = f"{type(exc).__name__}: {exc}"
                    model.solver_compiles = False
            if self.export_calculix_umat:
                try:
                    model.calculix_umat_path = write_calculix_umat(
                        material, output_dir / (stem + "_umat.f90"), profile=material.profile
                    )
                    model.calculix_export_detail = "Source generated for dynamic loading"
                except UnsupportedMaterialExport as exc:
                    model.calculix_export_detail = f"Unsupported: {exc}"
                except Exception as exc:
                    model.calculix_export_detail = f"{type(exc).__name__}: {exc}"


class KeepSystemAwake:
    def __enter__(self):
        if platform.system() == "Windows":
            # ES_CONTINUOUS (0x80000000) | ES_SYSTEM_REQUIRED (0x00000001)
            self.es_flags = 0x80000000 | 0x00000001
            ctypes.windll.kernel32.SetThreadExecutionState(self.es_flags)
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        if platform.system() == "Windows":
            # Visszaállítja az alapértelmezett állapotot (csak ES_CONTINUOUS)
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
