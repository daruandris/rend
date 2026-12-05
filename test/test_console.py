"""User-visible log severities and suppression of raw Python warnings."""

import re
import warnings

from rend.console import InputDataNotice, Logger


ANSI_ESCAPE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")


def strip_ansi(text: str) -> str:
    """Remove ANSI escape sequences without changing message content."""
    return ANSI_ESCAPE.sub("", text)


def test_regular_severities_print_without_verbose(capsys):
    logger = Logger(False)

    logger.info("started")
    logger.warning("important")
    logger.error(ValueError("invalid value"))

    output = strip_ansi(capsys.readouterr().out)

    assert "[info] started" in output
    assert "[warning] important" in output
    assert "[error] ValueError: invalid value" in output
    assert "Traceback" not in output


def test_generation_logs_are_verbose_only(capsys):
    for enabled in (False, True):
        Logger(enabled).generation(25, 0.01, "x")
        output = strip_ansi(capsys.readouterr().out)
        assert ("[gen 0025]" in output) is enabled


def test_captured_notices_and_warnings_are_printed_once(capsys):
    logger = Logger()

    with logger.collect_warnings():
        for _ in range(2):
            warnings.warn("Review units", UserWarning)
            warnings.warn("Unused CSV columns", InputDataNotice)
    logger.warning(" Review units ")

    output = strip_ansi(capsys.readouterr().out)

    assert output.count("[warning] Review units") == 1
    assert output.count("[info] Unused CSV columns") == 1
