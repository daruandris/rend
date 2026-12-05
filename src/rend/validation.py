# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""GPL-free finite-element validation using JAX + NumPy/SciPy.

The isochoric and cell-volume regularization retains the original physical
energy and units; this is a reference solver, not industrial certification.
"""

import numpy as np
import traceback
from .fe_backend import FEMMaterial, solve, patch
from rend.model import MaterialModel


def _fe_exception(exc):
    """Preserve the traceback site in each per-model validation failure."""
    loc = traceback.extract_tb(exc.__traceback__)
    if loc:
        last = loc[-1]
        return f"{type(exc).__name__}: {exc} [{last.filename}:{last.lineno} in {last.name}]"
    return f"{type(exc).__name__}: {exc}"


class Validator:
    def __init__(
        self,
        load_type="uniaxial",
        is_compressible=False,
        fiber_directions=None,
        stress_unit="MPa",
        profile="",
        lambda_min=0.8,
        lambda_max=1.5,
        gamma_max=0.5,
        reference_stress=1.0,
        biaxial_lambda_max=None,
        validation_ranges=None,
        disabled_validation_modes=(),
        kinematic=True,
        robustness=True,
        benchmark=False,
        convergence=False,
    ):
        if stress_unit not in ("Pa", "kPa", "MPa"):
            raise ValueError(f"Unsupported stress unit: {stress_unit}; use Pa, kPa or MPa")
        self.load_type = load_type
        self.is_compressible = is_compressible
        self.profile = profile
        self.is_anisotropic = profile in {
            "incompressible_anisotropic",
            "incompressible_anisotropic_dispersive",
            "compressible_anisotropic",
            "compressible_cubic",
        }
        self.lambda_min = float(lambda_min)
        self.lambda_max = float(lambda_max)
        self.biaxial_lambda_max = (
            self.lambda_max if biaxial_lambda_max is None else float(biaxial_lambda_max)
        )
        if self.biaxial_lambda_max < self.lambda_min:
            raise ValueError("Biaxial validation max must be >= validation_lambda_min")
        self.gamma_max = max(0.0, float(gamma_max))
        self.ranges = validation_ranges or {}
        self.disabled_modes = set(disabled_validation_modes)
        self.do_kinematic = kinematic
        self.do_robustness = robustness
        self.do_benchmark = benchmark
        self.do_convergence = convergence
        for key, value in self.ranges.items():
            if key not in {"uniaxial", "biaxial", "planar", "shear", "volumetric"}:
                raise ValueError(f"Unknown FE validation range: {key}")
            lo, hi = float(value["min"]), float(value["max"])
            if not (np.isfinite(lo) and np.isfinite(hi) and hi >= lo):
                raise ValueError(f"Invalid {key} validation range")
            if key != "shear" and lo <= 0:
                raise ValueError(f"Stretch range {key} must be positive")
        self.stress_unit = stress_unit
        # Both W and stress data already use their CSV units. No MPa conversion.
        # This K is for the regularized nearly-incompressible FE test only.
        self.bulk = 100.0 * max(float(reference_stress), 1e-6)
        self.fiber_kwargs = {
            f"X{i}_Vec3": np.asarray(a, dtype=float)
            for i, a in enumerate(fiber_directions or [], start=1)
        }

    def validate_pareto_front(self, pareto_models: list[MaterialModel]):
        for model in pareto_models:
            model.passed_validation = None
            model.failure_reason = ""
            # Direct Validator users may not initialize optional status fields.
            for stage in ("kinematic", "robustness", "benchmark", "convergence"):
                setattr(model, f"fe_{stage}_status", None)
                setattr(model, f"fe_{stage}_reason", "")
            try:
                if model.get_numpy_function() is None:
                    raise ValueError("Symbolic equation could not be evaluated")
                material = self._create_fe_material(model)
            except Exception as exc:
                for check in ("kinematic", "robustness", "benchmark", "convergence"):
                    if getattr(self, f"do_{check}"):
                        setattr(model, f"fe_{check}_status", False)
                        setattr(model, f"fe_{check}_reason", _fe_exception(exc))
                model.passed_validation = False
                model.failure_reason = str(exc)
                continue
            for check, method in (
                ("kinematic", self._step1_kinematic_cross_validation),
                ("robustness", self._step2_industrial),
                ("benchmark", lambda material: self._step3_patch_benchmark(model, material)),
                ("convergence", lambda material: self._step4_convergence(model, material)),
            ):
                if not getattr(self, f"do_{check}"):
                    continue
                try:
                    passed, reason = method(material)
                except Exception as exc:
                    passed, reason = False, _fe_exception(exc)
                setattr(model, f"fe_{check}_status", None if passed is None else bool(passed))
                setattr(model, f"fe_{check}_reason", reason)
            # Enabled-but-unverified tests must not become aggregate PASS.
            selected = [
                getattr(model, f"fe_{check}_status")
                for check in ("kinematic", "robustness", "benchmark", "convergence")
                if getattr(self, f"do_{check}")
            ]
            from .fe_convergence import aggregate_status

            model.passed_validation = aggregate_status(selected)
            model.failure_reason = "; ".join(
                getattr(model, f"fe_{check}_reason")
                for check in ("kinematic", "robustness", "benchmark", "convergence")
                if getattr(model, f"fe_{check}_status") is False
            )
        return pareto_models

    def _create_fe_material(self, model: MaterialModel):
        return FEMMaterial(
            model, compressible=self.is_compressible, bulk=self.bulk, fibers=self.fiber_kwargs
        )

    def _run(self, material, mode, end_move, n=2, steps_count=5, clamp=False):
        if abs(end_move) < 1e-9:
            return True, "Skipped: zero requested deformation"
        try:
            result = solve(material, mode, end_move, n=n, increments=steps_count, clamp=clamp)
            if not all(v < 1e-5 for v in result.newton_final_residuals):
                return False, f"{mode}: Newton residual exceeded tolerance"
            rescue = sum(result.recovery_iterations)
            return True, (
                f"equilibrium recovery used {rescue} L-BFGS iterations; "
                f"final residual <= {max(result.newton_final_residuals):.3g}"
                if rescue
                else ""
            )
        except Exception as exc:
            return False, f"{mode}: {_fe_exception(exc)}"

    def _span(self, mode):
        defaults = {
            "uniaxial": (self.lambda_min, self.lambda_max),
            "biaxial": (self.lambda_min, self.biaxial_lambda_max),
            "shear": (0.0, self.gamma_max),
            "planar": (self.lambda_min, self.lambda_max),
        }
        if mode in self.ranges:
            return float(self.ranges[mode]["min"]), float(self.ranges[mode]["max"])
        return defaults[mode]

    def _load_cases(self, cap=0.2):
        """Explicit ranges, not observed CSV modes. FE travel is limited;
        the FULL domain is checked by Rust + final float64 probing.
        """
        for mode in ("uniaxial", "biaxial"):
            if mode in self.disabled_modes:
                continue
            lo, hi = self._span(mode)
            for end in (max(-cap, min(0.0, lo - 1.0)), min(cap, max(0.0, hi - 1.0))):
                if abs(end) > 1e-8:
                    yield mode, end
        if "shear" in self.disabled_modes:
            return
        gamma_min, gamma_max = self._span("shear")
        for end in (max(-cap, min(0.0, gamma_min)), min(cap, max(0.0, gamma_max))):
            if abs(end) > 1e-8:
                yield "shear", end

    def _step1_kinematic_cross_validation(self, umat):
        # Both tension and compression are probed when configured.
        for mode, displacement in self._load_cases(cap=0.20):
            passed, reason = self._run(umat, mode, displacement, n=2)
            if not passed:
                return False, reason
        return True, ""

    def _step2_industrial(self, umat):
        """Two-mesh/two-load-increment solver robustness smoke test.

        NOTE: This is NOT a mesh convergence proof because the current
        wrapper does not extract comparable reaction forces or energy errors.
        Do not label it an industrial qualification.
        """
        cases = list(self._load_cases(cap=0.30))
        if not cases:
            return False, "No nontrivial FE-compatible loading was configured"
        # Anisotropic tissue: prioritize the strongest biaxial case;
        # otherwise prioritize the largest configured FE loading.
        if self.is_anisotropic:
            cases.sort(key=lambda c: (c[0] == "biaxial", abs(c[1])), reverse=True)
        else:
            cases.sort(key=lambda c: abs(c[1]), reverse=True)
        mode, displacement = cases[0]
        details = []
        for mesh_n, increments in ((4, 5), (6, 10)):
            passed, reason = self._run(
                umat,
                mode,
                displacement,
                n=mesh_n,
                steps_count=increments,
                clamp=(mode == "uniaxial"),
            )
            if not passed:
                return False, f"mesh={mesh_n}, steps={increments}: {reason}"
            if reason:
                details.append(f"mesh={mesh_n}, steps={increments}: {reason}")
        return True, "; ".join(details)

    def _benchmark_states(self):
        """Finite, determinant-positive test states for every profile.

        Cases outside enabled validation families are omitted. FE patch tests
        cannot establish valid predictions between sampled states.
        """
        eye = np.eye(3)
        cases = [("identity", eye)]
        cases.append(
            ("rigid_rotation", np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]))
        )
        load = list(self._load_cases(cap=0.25))
        for mode, delta in load:
            f = eye.copy()
            if mode == "uniaxial":
                stretch = 1 + delta
                f = np.diag(
                    [
                        stretch,
                        1.0 if self.is_compressible else 1 / np.sqrt(stretch),
                        1.0 if self.is_compressible else 1 / np.sqrt(stretch),
                    ]
                )
            elif mode == "biaxial":
                stretch = 1 + delta
                f = np.diag([stretch, stretch, 1.0 if self.is_compressible else stretch**-2])
            elif mode == "shear":
                f[0, 1] = delta
            cases.append((mode + ("_compression" if delta < 0 else "_tension"), f))
        if self.is_compressible and "volumetric" not in self.disabled_modes:
            interval = self.ranges.get("volumetric", {"min": 0.9 ** (1 / 3), "max": 1.1 ** (1 / 3)})
            for value in (interval["min"], interval["max"]):
                # The input is principal stretch. The FE limits are J = 0.75 and 1.25.
                stretch = min(1.25 ** (1 / 3), max(0.75 ** (1 / 3), float(value)))
                if abs(stretch**3 - 1) > 1e-8:
                    cases.append(("volumetric", eye * stretch))
        f = np.array([[1.05, 0.06, 0.02], [0.0, 0.97, 0.04], [0.0, 0.0, 1.0]])
        if not self.is_compressible:
            f /= np.linalg.det(f) ** (1 / 3)
        cases.append(("general_3D", f))
        if self.is_anisotropic:
            for axis in range(3):
                f = eye.copy()
                f[axis, axis] = 1.08
                if not self.is_compressible:
                    f /= np.linalg.det(f) ** (1 / 3)
                cases.append((f"anisotropic_axis_{axis}", f))
        # The unloading path is elastic: no state variables, W(F) is path independent.
        cases.extend(
            [
                ("load_cycle_peak", eye + 0.08 * np.outer([1, 0, 0], [0, 1, 0])),
                ("load_cycle_return", eye),
            ]
        )
        return cases

    def _step3_patch_benchmark(self, model, material):
        """Affine hex patches: deformation, PK1 stress and face reactions."""
        func = model.get_numpy_function()
        if func is None:
            return False, "No evaluable model"
        details = []
        h = 1e-5
        for name, f in self._benchmark_states():
            try:

                def energy(mat):
                    if not self.is_compressible:
                        mat = mat / np.linalg.det(mat) ** (1.0 / 3.0)
                    return float(np.asarray(func(X0_Mat3=mat, **self.fiber_kwargs)).reshape(-1)[0])

                p_reference = np.zeros((3, 3))
                for i in range(3):
                    for j in range(3):
                        perturb = np.zeros((3, 3))
                        perturb[i, j] = h
                        p_reference[i, j] = (energy(f + perturb) - energy(f - perturb)) / (2 * h)
                if not self.is_compressible:
                    J = float(np.linalg.det(f))
                    p_reference += self.bulk * (J - 1) * J * np.linalg.inv(f).T
                for n in (2, 3):
                    xyz, Fs, Ps, forces, _ = patch(material, f, n)
                    if not np.isfinite(Fs).all() or not np.isfinite(Ps).all():
                        raise ArithmeticError("Nonfinite FE stress or kinematics")
                    if not np.allclose(Fs, f, atol=1e-7, rtol=1e-5):
                        raise AssertionError("FE deformation gradient differs from prescribed F")
                    if not np.allclose(Ps, p_reference, atol=1e-3, rtol=3e-2):
                        raise AssertionError("FE PK1 stress differs from finite-difference P")
                    span = np.ptp(xyz, axis=0)
                    for axis in range(3):
                        face = np.isclose(xyz[:, axis], xyz[:, axis].max())
                        actual = np.sum(forces[face], axis=0)
                        expected = p_reference[:, axis] * np.prod(np.delete(span, axis))
                        tol = 1e-3 + 0.03 * max(float(np.linalg.norm(expected)), 1.0)
                        if np.linalg.norm(actual - expected) > tol:
                            raise AssertionError(
                                f"face {axis} reaction mismatch: {actual} vs {expected}"
                            )
                details.append(name)
            except Exception as exc:
                return False, f"patch {name}: {_fe_exception(exc)}"
        return True, (
            f"Affine two-mesh patches: F, PK1 and 3 face reactions verified "
            f"for {len(details)} sampled states; this is not a Newton test"
        )

    def _step4_convergence(self, model, material):
        """Free-DOF, clamped nonhomogeneous mesh/increment sensitivity.

        Tests reaction, volume-mean PK1 stress, *total regularized* internal
        energy and Newton residuals. Mesh density and load increments are
        varied INDEPENDENTLY. Passing is sensitivity evidence, not a formal
        three-grid convergence proof.
        """
        from .fe_convergence import evaluate_case, compare_independent_studies

        cases = [case for case in self._load_cases(cap=0.12) if case[0] == "uniaxial"]
        if not cases:
            cases = list(self._load_cases(cap=0.12))
        if not cases:
            return None, "No nonzero supported FE load was configured"
        mode, displacement = max(cases, key=lambda x: abs(x[1]))
        # 3 FE solves, not 4: (6,10) is shared by both studies.
        settings = ((4, 10), (6, 5), (6, 10))
        details = {
            f"{n}x{n}x{n}_steps{steps}": evaluate_case(
                self,
                material,
                model,
                mesh_n=n,
                increments=steps,
                mode=mode,
                move=displacement,
            )
            for n, steps in settings
        }
        status, metrics = compare_independent_studies(
            details["4x4x4_steps10"],
            details["6x6x6_steps10"],
            details["6x6x6_steps5"],
            details["6x6x6_steps10"],
        )
        model.fe_convergence_metrics = {
            "cases": details,
            "comparison": metrics,
            "formulation": (
                "compressible_total"
                if self.is_compressible
                else "near_incompressible_regularized_total"
            ),
            "loading": {"mode": mode, "end_displacement": displacement},
        }
        count_failures = sum(
            result["passed"] is False
            for study in ("mesh", "increments")
            for result in metrics[study].values()
        )
        count_unverified = sum(
            result["passed"] is None
            for study in ("mesh", "increments")
            for result in metrics[study].values()
        )
        return status, (
            f"Independent mesh (4→6, 10 steps) and increment (5→10, mesh 6) "
            f"sensitivity checks: {count_failures} FAILED, {count_unverified} UNVERIFIED; "
            "individual results in the table below."
        )
