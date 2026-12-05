# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

from contextlib import nullcontext

from .config import SHEAR_COMPONENTS
import numpy as np
import warnings


def generate_deformation(
    mode: str,
    stretch: float,
    tag: str,
    is_compressible: bool,
    exact_stretches: list = None,
) -> np.ndarray:
    F = np.eye(3)
    if mode in ["uniaxial", "uniaxial_volumetric"]:
        # Prefer measured lateral stretches whenever available.
        if exact_stretches:
            F[0, 0] = exact_stretches[0]
            if len(exact_stretches) > 1:
                F[1, 1] = exact_stretches[1]
                F[2, 2] = (
                    exact_stretches[2]
                    if len(exact_stretches) > 2
                    else (
                        1.0 / (exact_stretches[0] * exact_stretches[1])
                        if not is_compressible
                        else exact_stretches[1]
                    )
                )
            elif not is_compressible:
                F[1, 1] = F[2, 2] = 1.0 / np.sqrt(exact_stretches[0])
        else:
            F[0, 0] = stretch
            if not is_compressible:
                l_trans = 1.0 / np.sqrt(max(stretch, 1e-9))
                F[1, 1] = l_trans
                F[2, 2] = l_trans
    elif mode in ["biaxial", "biaxial_volumetric"]:
        if exact_stretches:
            F[0, 0] = exact_stretches[0]
            F[1, 1] = exact_stretches[1] if len(exact_stretches) > 1 else exact_stretches[0]
            if len(exact_stretches) > 2:
                F[2, 2] = exact_stretches[2]
            elif not is_compressible:
                F[2, 2] = 1.0 / (F[0, 0] * F[1, 1])
        else:
            ratio_x, ratio_y = 1.0, 1.0
            if ":" in tag:
                try:
                    parts = tag.split(":")
                    ratio_x = float(parts[0])
                    ratio_y = float(parts[1])
                except ValueError:
                    pass
            l1 = 1.0 + ratio_x * (stretch - 1.0)
            l2 = 1.0 + ratio_y * (stretch - 1.0)
            F[0, 0] = l1
            F[1, 1] = l2
            if not is_compressible:
                F[2, 2] = 1.0 / max(1e-9, l1 * l2)
    elif mode == "planar":
        lam = exact_stretches[0] if exact_stretches else stretch
        if not np.isfinite(lam) or lam <= 0:
            raise ValueError("Planar axial stretch must be finite and positive.")
        if is_compressible:
            if (
                exact_stretches is None
                or len(exact_stretches) != 3
                or not np.isfinite(exact_stretches[1])
                or not 1.0 - 1e-6 <= exact_stretches[1] <= 1.0 + 1e-6
                or not np.isfinite(exact_stretches[2])
                or exact_stretches[2] <= 0
            ):
                raise ValueError(
                    "Compressible planar requires Stretch_2=1 and a positive thickness stretch."
                )
            F[2, 2] = exact_stretches[2]
        else:
            F[2, 2] = 1.0 / lam
        F[0, 0] = lam
    elif mode == "shear":
        i, j = SHEAR_COMPONENTS.get(tag.lower(), (0, 1))
        F[i, j] = stretch
    elif mode == "volumetric":
        j_third = stretch ** (1.0 / 3.0)
        F[0, 0] = F[1, 1] = F[2, 2] = j_third
    return F


def compute_stress(
    numpy_func,
    F: np.ndarray,
    mode: str,
    tag: str,
    is_compressible: bool,
    fiber_kwargs: dict,
    eps: float = 1e-3,
    idx: int = 0,
) -> float:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")

            # Perturbed states for centered finite differences.
            F_plus = F.copy()
            F_minus = F.copy()

            if mode in ("uniaxial", "biaxial", "planar"):
                F_plus[idx, idx] += eps
                F_minus[idx, idx] -= eps

                if not is_compressible:
                    if mode in ("uniaxial", "planar"):
                        # Hold F22 fixed; enforce J=1 through F33.
                        F_plus[2, 2] = 1.0 / (F_plus[0, 0] * F_plus[1, 1])
                        F_minus[2, 2] = 1.0 / (F_minus[0, 0] * F_minus[1, 1])

                    elif mode == "biaxial":
                        # Enforce incompressibility for biaxial perturbations.
                        F_plus[2, 2] = 1.0 / max(1e-9, F_plus[0, 0] * F_plus[1, 1])
                        F_minus[2, 2] = 1.0 / max(1e-9, F_minus[0, 0] * F_minus[1, 1])

                W_plus = numpy_func(X0_Mat3=F_plus, **fiber_kwargs)
                W_minus = numpy_func(X0_Mat3=F_minus, **fiber_kwargs)
                return float((W_plus - W_minus) / (2.0 * eps))

            elif mode in ("uniaxial_volumetric", "biaxial_volumetric", "volumetric"):
                # Evaluate all three normal stress components.
                def get_p_comp(i, j):
                    F_p = F.copy()
                    F_p[i, j] += eps
                    F_m = F.copy()
                    F_m[i, j] -= eps
                    W_p = numpy_func(X0_Mat3=F_p, **fiber_kwargs)
                    W_m = numpy_func(X0_Mat3=F_m, **fiber_kwargs)
                    return (W_p - W_m) / (2.0 * eps)

                P11 = get_p_comp(0, 0)
                P22 = get_p_comp(1, 1)
                P33 = get_p_comp(2, 2)

                J = F[0, 0] * F[1, 1] * F[2, 2]
                return float(-(P11 * F[0, 0] + P22 * F[1, 1] + P33 * F[2, 2]) / (3.0 * J))

            elif mode == "shear":
                i, j = SHEAR_COMPONENTS.get(tag.lower(), (0, 1))
                F_plus[i, j] += eps
                F_minus[i, j] -= eps

                W_plus = numpy_func(X0_Mat3=F_plus, **fiber_kwargs)
                W_minus = numpy_func(X0_Mat3=F_minus, **fiber_kwargs)
                return float((W_plus - W_minus) / (2.0 * eps))

    except Exception:
        pass

    return np.nan


class MultiPlotter:
    """Lazy interactive display and independent, off-screen report figures."""

    LABELS = {
        "uniaxial": ("Principal stretch $\\lambda_1$ [-]", "Nominal stress $P_{11}$"),
        "uniaxial_volumetric": ("Volume ratio $J$ [-]", "Inferred mean Cauchy pressure $p$"),
        "biaxial": ("Principal stretch [-]", "Nominal stress $P_{11}$"),
        "biaxial_volumetric": ("Volume ratio $J$ [-]", "Inferred mean Cauchy pressure $p$"),
        "planar": ("Principal stretch $\\lambda_1$ [-]", "Nominal stress $P_{11}$"),
        "shear": ("Engineering shear $\\gamma$ [-]", "Shear stress $P_{ij}$"),
        "volumetric": ("Volume ratio $J$ [-]", "Hydrostatic pressure $p$"),
    }

    def __init__(
        self,
        is_compressible,
        solid_data,
        fiber_directions=(),
        stress_unit="MPa",
        *,
        gui_events=nullcontext,
    ):
        self.is_compressible = is_compressible
        self.stress_unit = stress_unit
        self._gui_events = gui_events
        self.fiber_kwargs = {
            f"X{i}_Vec3": np.asarray(v, dtype=float) for i, v in enumerate(fiber_directions, 1)
        }
        self.data = {}
        for row in solid_data:
            mode, tag = row["test_type"], row["tag"]
            entry = self.data.setdefault(mode, {}).setdefault(
                tag, {"x": [], "y": [], "stretches": [], "stresses": [], "idx": 0}
            )
            idx = (
                1
                if mode == "biaxial"
                and ("0:1" in tag or "strip-y" in tag.lower())
                and len(row["stresses"]) > 1
                else 0
            )
            entry["idx"] = idx
            entry["x"].append(row["stretches"][idx])
            entry["y"].append(row["stresses"][idx])
            entry["stretches"].append(row["stretches"])
            entry["stresses"].append(row["stresses"])
            if self.is_compressible and mode in ("uniaxial", "biaxial"):
                if mode == "uniaxial" and len(row["stretches"]) > 1:
                    l1, l2 = row["stretches"][:2]
                    l3 = row["stretches"][2] if len(row["stretches"]) > 2 else l2
                    J = l1 * l2 * l3
                    p = -row["stresses"][0] * l1 / (3 * J)
                elif mode == "biaxial" and len(row["stretches"]) > 2:
                    l1, l2, l3 = row["stretches"][:3]
                    J = l1 * l2 * l3
                    p = -(row["stresses"][0] * l1 + row["stresses"][-1] * l2) / (3 * J)
                else:
                    continue
                extra = self.data.setdefault(f"{mode}_volumetric", {}).setdefault(
                    tag, {"x": [], "y": [], "stretches": [], "idx": -1}
                )
                extra["x"].append(J)
                extra["y"].append(p)
                extra["stretches"].append(row["stretches"])
        order = (
            "uniaxial",
            "uniaxial_volumetric",
            "biaxial",
            "biaxial_volumetric",
            "planar",
            "shear",
            "volumetric",
        )
        self.active_modes = [name for name in order if name in self.data]
        self.fig = None  # In particular: no empty window before the first live update.
        self.axes = {}
        self.predicted_lines = {}
        self._equation_title = None
        self._live_latex = ""
        self._live_status = ""

    def _grid(self, fig):
        columns = min(3, max(1, len(self.active_modes)))
        rows = max(1, (len(self.active_modes) + columns - 1) // columns)
        axes = fig.subplots(rows, columns, squeeze=False).flatten()
        return {mode: ax for mode, ax in zip(self.active_modes, axes)}, axes

    def _setup(self, axes):
        for mode, ax in axes.items():
            for i, (tag, data) in enumerate(self.data[mode].items()):
                x = np.asarray(data["x"], dtype=float)
                y = np.asarray(data["y"], dtype=float)
                ax.plot(
                    x,
                    y,
                    "o",
                    markersize=3.8,
                    alpha=0.7,
                    label=f"Measured: {tag}",
                    color=f"C{i % 10}",
                )
            ax.set_title(mode.replace("_", " ").title(), fontsize=11)
            xlab, ylab = self.LABELS[mode]
            ax.set_xlabel(xlab)
            ax.set_ylabel(f"{ylab} [{self.stress_unit}]")
            ax.grid(alpha=0.25)
            ax.legend(loc="best", fontsize=7)

    def _predictions(self, model, mode, tag, max_points):
        func = model.get_numpy_function()
        if func is None:
            return np.array([]), np.array([])
        data = self.data[mode][tag]
        x_obs = np.asarray(data["x"], dtype=float)
        if len(x_obs) == 0:
            return np.array([]), np.array([])
        # A derived pressure-vs-J trace is parametric in the *loading path*,
        # not a single-valued pressure function of J. For example, an
        # experimental compression path can have several turning points in J;
        # sorting by J interleaves distinct branches and draws diagonal spikes.
        # Preserve per-(mode, tag) CSV observation order ONLY for these traces.
        # Ordinary uniaxial, biaxial, shear and directly measured volumetric
        # plots retain the original x-sorted behavior.
        derived_pressure = mode in ("uniaxial_volumetric", "biaxial_volumetric")
        indices = np.arange(len(x_obs)) if derived_pressure else np.argsort(x_obs)
        x_sorted = x_obs[indices]
        stretches = [data["stretches"][int(k)] for k in indices]
        if len(x_obs) < 2 or self.is_compressible or any(len(row) > 1 for row in stretches):
            sample = np.linspace(0, len(indices) - 1, min(max_points, len(indices))).astype(int)
            xs = x_sorted[sample]
            exact = [stretches[k] for k in sample]
        else:
            xs = np.linspace(float(x_sorted.min()), float(x_sorted.max()), max_points)
            exact = [None] * len(xs)
        values = []
        for x, row in zip(xs, exact):
            try:
                F = generate_deformation(
                    mode,
                    float(x),
                    tag,
                    self.is_compressible,
                    exact_stretches=row,
                )
                y = compute_stress(
                    func,
                    F,
                    mode,
                    tag,
                    self.is_compressible,
                    self.fiber_kwargs,
                    idx=data["idx"],
                )
                values.append(float(y) if np.isfinite(y) else np.nan)
            except (ValueError, ArithmeticError, TypeError, OverflowError):
                values.append(np.nan)
        return xs, np.asarray(values)

    @staticmethod
    def _maximize_window(manager):
        """Maximize an ordinary window without entering borderless full-screen mode."""
        window = getattr(manager, "window", None)
        if window is None:
            return
        try:
            if hasattr(window, "showMaximized"):  # QtAgg
                window.showMaximized()
            elif hasattr(window, "state"):  # TkAgg on Windows
                window.state("zoomed")
            elif hasattr(window, "Maximize"):  # WxAgg
                window.Maximize(True)
            elif hasattr(window, "maximize"):  # GTK
                window.maximize()
        except (AttributeError, RuntimeError, ValueError, TypeError):
            # A normal, resizable window is preferable to forcing full screen.
            pass

    def _process_events(self, seconds=0.03):
        """Service GUI events without pyplot.pause() reactivating the window."""
        if self.fig is None:
            return
        import matplotlib.pyplot as plt

        if not plt.fignum_exists(self.fig.number):
            return
        canvas = self.fig.canvas
        with self._gui_events():
            try:
                canvas.start_event_loop(seconds)
            except (NotImplementedError, AttributeError, RuntimeError):
                if plt.fignum_exists(self.fig.number):
                    canvas.flush_events()

    def _update_equation_title(self):
        """Render Rust LaTeX using built-in MathText and fit it to the window."""
        if self.fig is None:
            return
        base_size = 12.0
        if not self._live_latex:
            self._equation_title.set(text=self._live_status, fontsize=base_size)
            return
        from matplotlib.font_manager import FontProperties
        from matplotlib.mathtext import MathTextParser

        # MathText requires $ delimiters; Rust emits LaTeX without them.
        equation = self._live_latex.strip()
        if equation.startswith("\\[") and equation.endswith("\\]"):
            equation = equation[2:-2].strip()
        elif equation.startswith("\\(") and equation.endswith("\\)"):
            equation = equation[2:-2].strip()
        elif equation.startswith("$$") and equation.endswith("$$"):
            equation = equation[2:-2].strip()
        elif equation.startswith("$") and equation.endswith("$"):
            equation = equation[1:-1].strip()
        equation = equation.replace(r"\operatorname{", r"\mathrm{").replace(r"\text{", r"\mathrm{")
        if not equation.startswith("W ="):
            equation = "W = " + equation

        math_text = f"${equation}$"
        try:
            parser = MathTextParser("agg")
            metrics = parser.parse(math_text, dpi=self.fig.dpi, prop=FontProperties(size=base_size))
        except (ValueError, RuntimeError, KeyError):
            # Unrecognized Rust fallback operators should not crash live plotting.
            self._equation_title.set(text=self._live_status, fontsize=base_size)
            return

        available = self.fig.get_size_inches()[0] * self.fig.dpi * 0.92
        size = min(base_size, max(7.0, base_size * available / max(metrics.width, 1)))
        self._equation_title.set_text(self._live_status + "\n" + math_text)
        self._equation_title.set_fontsize(size)

    def _open_live(self):
        import matplotlib.pyplot as plt

        columns = min(3, max(1, len(self.active_modes)))
        rows = max(1, (len(self.active_modes) + columns - 1) // columns)
        self.fig = plt.figure(figsize=(17, min(13, 5.0 * rows + 2)), layout="constrained")
        self.axes, unused = self._grid(self.fig)
        for ax in unused[len(self.axes) :]:
            ax.set_visible(False)
        self._setup(self.axes)
        for mode, ax in self.axes.items():
            for i, tag in enumerate(self.data[mode]):
                (self.predicted_lines[(mode, tag)],) = ax.plot(
                    [],
                    [],
                    "-",
                    color=f"C{i % 10}",
                    lw=1.8,
                )
        self._equation_title = self.fig.suptitle("", fontsize=12)
        self.fig.canvas.manager.set_window_title("Rend - Live plot")
        self.fig.canvas.mpl_connect("resize_event", lambda event: self._update_equation_title())
        self.fig.canvas.mpl_connect(
            "key_press_event", lambda event: plt.close(self.fig) if event.key == "escape" else None
        )
        # Agg is a headless rendering backend: plt.show() emits a UserWarning.
        # GUI backends still open and maximize the normal, resizable window.
        if plt.get_backend().lower() != "agg":
            plt.show(block=False)  # Called once, not on every generation.
            self._maximize_window(self.fig.canvas.manager)

    def update_live(self, generation, mse, latex, model):
        import matplotlib.pyplot as plt

        if self.fig is None or not plt.fignum_exists(self.fig.number):
            if self.fig is not None:  # Closed manually: do not reopen it.
                return
            with self._gui_events():
                self._open_live()
        for mode in self.active_modes:
            for tag in self.data[mode]:
                # More samples resolve tight J turning points without slowing
                # normal (non-volumetric) live curves.
                resolution = 100 if mode in ("uniaxial_volumetric", "biaxial_volumetric") else 50
                xs, ys = self._predictions(model, mode, tag, resolution)
                self.predicted_lines[(mode, tag)].set_data(xs, ys)
        self._live_latex = str(latex or "")
        self._live_status = f"Generation {generation}  |  MSE {mse:.5g}"
        self._update_equation_title()
        with self._gui_events():
            self.fig.canvas.draw_idle()
        self._process_events(0.02)

    def pump_events(self):
        self._process_events(0.03)

    def finish_live(self, seconds=30):
        if self.fig is None:
            return
        import matplotlib.pyplot as plt
        import time

        until = time.monotonic() + seconds
        while (remaining := until - time.monotonic()) > 0 and plt.fignum_exists(self.fig.number):
            self._process_events(min(0.1, remaining))
        with self._gui_events():
            plt.close(self.fig)
            self.fig = None

    def get_single_model_plot_base64(self, model):
        import base64
        import io
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_agg import FigureCanvasAgg

        if model.get_numpy_function() is None:
            return ""
        columns = min(3, max(1, len(self.active_modes)))
        rows = max(1, (len(self.active_modes) + columns - 1) // columns)
        fig = Figure(figsize=(max(8, 4.8 * columns), 4.1 * rows), layout="constrained")
        FigureCanvasAgg(fig)
        axes, unused = self._grid(fig)
        for ax in unused[len(axes) :]:
            ax.set_visible(False)
        self._setup(axes)
        for mode, ax in axes.items():
            for i, tag in enumerate(self.data[mode]):
                xs, ys = self._predictions(model, mode, tag, 120)
                ax.plot(xs, ys, "-", color=f"C{i % 10}", lw=1.9, label=f"Predicted: {tag}")
            ax.legend(fontsize=9)
        out = io.BytesIO()
        fig.savefig(out, format="png", dpi=140)
        return base64.b64encode(out.getvalue()).decode("ascii")

    def compute_r2_scores(self, model):
        result = {"global": np.nan, "modes": {}, "tags": {}}
        experimental, predicted = [], []
        all_valid = True
        for mode in self.active_modes:
            if mode in ("uniaxial_volumetric", "biaxial_volumetric"):
                continue  # Inferred pressures are not independent measurements.
            m_exp, m_pred = [], []
            mode_valid = True
            result["tags"][mode] = {}
            for tag in self.data[mode]:
                observed, y = self._predictions_at_measurements(model, mode, tag)
                if len(y) != len(observed) or not np.all(np.isfinite(y)):
                    score = np.nan
                    mode_valid = False
                else:
                    score = self._r2(observed, y)
                    m_exp.extend(observed)
                    m_pred.extend(y)
                result["tags"][mode][tag] = score
            result["modes"][mode] = self._r2(m_exp, m_pred) if mode_valid else np.nan
            if mode_valid:
                experimental.extend(m_exp)
                predicted.extend(m_pred)
            else:
                all_valid = False
        if all_valid:
            result["global"] = self._r2(experimental, predicted)
        return result

    def _predictions_at_measurements(self, model, mode, tag):
        func = model.get_numpy_function()
        if func is None:
            return [], []
        data = self.data[mode][tag]
        observed, predicted = [], []
        for x, stretches, stresses in zip(data["x"], data["stretches"], data["stresses"]):
            try:
                f = generate_deformation(
                    mode,
                    x,
                    tag,
                    self.is_compressible,
                    exact_stretches=stretches,
                )
            except Exception:
                observed.extend(stresses)
                predicted.extend([np.nan] * len(stresses))
                continue
            for idx, stress in enumerate(stresses):
                observed.append(stress)
                predicted.append(
                    compute_stress(
                        func,
                        f,
                        mode,
                        tag,
                        self.is_compressible,
                        self.fiber_kwargs,
                        idx=idx,
                    )
                )
        return observed, predicted

    @staticmethod
    def _r2(obs, pred):
        obs = np.asarray(obs, dtype=float)
        pred = np.asarray(pred, dtype=float)
        if len(obs) < 2 or not np.all(np.isfinite(obs)) or not np.all(np.isfinite(pred)):
            return np.nan
        total = np.sum((obs - np.mean(obs)) ** 2)
        return float(1 - np.sum((obs - pred) ** 2) / total) if total > 0 else np.nan
