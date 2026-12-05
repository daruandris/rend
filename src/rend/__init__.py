# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""User-facing strain-energy symbolic regression API."""

from .config import (
    MaterialProfile,
    StressUnit,
    Operator,
    DeformationRange,
    ValidationRanges,
    EdgeWeighting,
    GroupWeighting,
    FEChecks,
    StrongEllipticityCheck,
    SearchPhysicsChecks,
    SearchConfig,
    PRESET_OPERATORS,
)

__all__ = [
    "MaterialRegressor",
    "DiscoveryResult",
    "MaterialProfile",
    "StressUnit",
    "Operator",
    "DeformationRange",
    "ValidationRanges",
    "EdgeWeighting",
    "GroupWeighting",
    "FEChecks",
    "StrongEllipticityCheck",
    "SearchPhysicsChecks",
    "PostSearchChecks",
    "SearchConfig",
    "ConstitutiveChecks",
    "ConstitutiveVerifier",
    "write_material_json",
    "write_abaqus_uhyper",
    "write_calculix_umat",
    "PRESET_OPERATORS",
]


def __getattr__(name):
    if name in ("ConstitutiveChecks", "ConstitutiveVerifier"):
        from .constitutive import ConstitutiveChecks, ConstitutiveVerifier

        return {
            "ConstitutiveChecks": ConstitutiveChecks,
            "ConstitutiveVerifier": ConstitutiveVerifier,
        }[name]
    if name == "write_material_json":
        from .material_export import write_material_json

        return write_material_json
    if name == "write_abaqus_uhyper":
        from .solver_integration.uhyper import write_abaqus_uhyper

        return write_abaqus_uhyper
    if name == "write_calculix_umat":
        from .solver_integration.calculix.abaqusnl import write_calculix_umat

        return write_calculix_umat
    if name in ("MaterialRegressor", "DiscoveryResult", "PostSearchChecks"):
        from .api import MaterialRegressor, DiscoveryResult, PostSearchChecks

        return {
            "MaterialRegressor": MaterialRegressor,
            "DiscoveryResult": DiscoveryResult,
            "PostSearchChecks": PostSearchChecks,
        }[name]
    raise AttributeError(name)
