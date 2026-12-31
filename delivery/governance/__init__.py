"""Governance rules as data.

This package root exports the column sensitivity types only. The promotion
policy is in ``delivery.governance.evaluate``, which is imported by name so that
``delivery.contracts`` can depend on the types without a cycle.
"""

from delivery.governance.classification import (
    MASKING,
    NOT_SENSITIVE,
    ColumnFlag,
    MaskStrategy,
    Sensitivity,
    SensitivityType,
    classify_column,
    disclaimer,
    flag_column,
    is_removed,
    sensitivity_type,
    sensitivity_types,
    suggested_type,
)

__all__ = [
    "MASKING",
    "NOT_SENSITIVE",
    "ColumnFlag",
    "MaskStrategy",
    "Sensitivity",
    "SensitivityType",
    "classify_column",
    "disclaimer",
    "flag_column",
    "is_removed",
    "sensitivity_type",
    "sensitivity_types",
    "suggested_type",
]
