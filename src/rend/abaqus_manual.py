# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Compatibility import for the Abaqus UHYPER verification deck."""

from .solver_integration.uhyper.deck import write_uhyper_manual_deck

__all__ = ["write_uhyper_manual_deck"]
