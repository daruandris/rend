# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Small consistent console logger without Python warning/traceback formatting."""

import warnings
from contextlib import contextmanager

try:
    from colorama import init, Fore, Style

    init(autoreset=True)
except ImportError:  # Color is optional; logging must remain functional.

    class _NoColor:
        CYAN = YELLOW = LIGHTRED_EX = LIGHTBLACK_EX = RESET_ALL = ""

    Fore = Style = _NoColor()


class InputDataWarning(UserWarning):
    """A measurement convention requires physical review."""


class InputDataNotice(InputDataWarning):
    """An input convention worth showing as console information."""


class Logger:
    def __init__(self, verbose=False):
        self.verbose = verbose
        self._seen_notices = set()

    def info(self, text):
        print(f"{Fore.CYAN}[info]{Style.RESET_ALL} {text}", flush=True)

    def generation(self, generation, mse, equation):
        if self.verbose:
            print(
                f"{Fore.CYAN}[gen {generation:04d}]{Style.RESET_ALL} "
                f"MSE={Fore.LIGHTBLACK_EX}{mse:.6e}{Style.RESET_ALL} | {equation}",
                flush=True,
            )

    def warning(self, text):
        self._emit_notice(text)

    def _emit_notice(self, text, *, informational=False):
        text = str(text).strip()
        if not text or text in self._seen_notices:
            return
        self._seen_notices.add(text)
        if informational:
            self.info(text)
        else:
            print(f"{Fore.YELLOW}[warning]{Style.RESET_ALL} {text}", flush=True)

    def error(self, exception):
        print(
            f"{Fore.LIGHTRED_EX}[error]{Style.RESET_ALL} {type(exception).__name__}: {exception}",
            flush=True,
        )

    @contextmanager
    def collect_warnings(self):
        """Display captured Python warnings once, using console formatting."""
        try:
            with warnings.catch_warnings(record=True) as recorded:
                warnings.simplefilter("always", InputDataWarning)
                yield
        finally:
            for item in recorded:
                self._emit_notice(
                    item.message, informational=issubclass(item.category, InputDataNotice)
                )


@contextmanager
def collect_model_warnings(messages):
    """Retain numerical diagnostics for the model report."""
    try:
        with warnings.catch_warnings(record=True) as recorded:
            warnings.simplefilter("always", RuntimeWarning)
            yield
    finally:
        for item in recorded:
            if issubclass(item.category, RuntimeWarning):
                message = str(item.message).strip()
                if message and message not in messages:
                    messages.append(message)
            else:
                warnings.warn_explicit(item.message, item.category, item.filename, item.lineno)
