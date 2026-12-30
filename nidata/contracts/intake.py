"""The use-case intake contract.

The delivery pipeline reads the child collections, which are rows as the wizard,
the seed files and uploaded extracts supply them, so their items stay open.
The ``governance`` block is typed: it records who is asking, who owns the data,
and what the requester said about ethics review and agreements.

A source column row may carry a recorded decision, read by
``nidata.governance.flag_column``: ``sensitivity`` (``RESTRICTED``,
``CONFIDENTIAL`` or ``NOT_SENSITIVE``), ``masking_strategy``, ``decision_by``
and ``decision_reason``.
"""

from __future__ import annotations

from typing import Any

from pydantic import ConfigDict, Field

from nidata.contracts.base import Contract
from nidata.contracts.governance import Governance

Row = dict[str, Any]


class UseCaseIntake(Contract):
    # Master-record columns beyond the three named here pass through untouched.
    model_config = ConfigDict(extra="allow")

    contract_version = "2.1.0"

    use_case_id: str = Field(min_length=1)
    use_case_name: str = Field(min_length=1)
    description: str = ""

    source_systems: list[Row] = Field(default_factory=list)
    source_tables: list[Row] = Field(default_factory=list)
    source_columns: list[Row] = Field(default_factory=list)
    target_tables: list[Row] = Field(default_factory=list)
    target_columns: list[Row] = Field(default_factory=list)
    functional_requirements: list[Row] = Field(default_factory=list)
    nonfunctional_requirements: list[Row] = Field(default_factory=list)
    data_quality_rules: list[Row] = Field(default_factory=list)
    transformation_rules: list[Row] = Field(default_factory=list)
    stakeholders: list[Row] = Field(default_factory=list)

    governance: Governance = Field(default_factory=Governance)
