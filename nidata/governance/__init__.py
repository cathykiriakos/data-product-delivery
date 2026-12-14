"""Governance rules as data.

This package root exports the column sensitivity types only. The promotion
policy is in ``nidata.governance.evaluate``, which is imported by name so that
``nidata.contracts`` can depend on the types without a cycle.
"""

from nidata.governance.classification import (
    DISCLAIMER,
    SENSITIVITY_TYPES,
    ColumnFlag,
    MaskStrategy,
    Sensitivity,
    SensitivityType,
    classify_column,
    flag_column,
    sensitivity_type,
)

__all__ = [
    "DISCLAIMER",
    "SENSITIVITY_TYPES",
    "ColumnFlag",
    "MaskStrategy",
    "Sensitivity",
    "SensitivityType",
    "classify_column",
    "flag_column",
    "sensitivity_type",
]
