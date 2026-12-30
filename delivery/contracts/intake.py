"""The use-case intake contract.

The delivery pipeline reads the child collections, which are rows as the wizard,
the seed files and uploaded extracts supply them, so their items stay open.
The ``governance`` block is typed: it records who is asking, who owns the data,
and what the requester said about ethics review and agreements.

A source column row may carry a recorded decision, read by
``delivery.governance.flag_column``: ``sensitivity`` (``RESTRICTED``,
``CONFIDENTIAL`` or ``NOT_SENSITIVE``), ``masking_strategy``, ``decision_by``
and ``decision_reason``. A row read from an uploaded file may also carry
``profiled_type``, the sensitivity type its values suggest.

``source_files`` records each uploaded extract. The file itself is not kept.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import ConfigDict, Field

from delivery.contracts.base import Contract, Part
from delivery.contracts.governance import Governance

Row = dict[str, Any]


class SourceFile(Part):
    """Where an uploaded extract came from. The checksum identifies the file."""

    file_name: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int = Field(ge=0)
    format: str
    tables: list[str] = Field(default_factory=list)
    row_count: int = Field(default=0, ge=0)
    profiled_on: date
    supplier: str = ""
    received_on: date | None = None
    agreement_reference: str = ""


class UseCaseIntake(Contract):
    # Master-record columns beyond the three named here pass through untouched.
    model_config = ConfigDict(extra="allow")

    contract_version = "3.0.0"

    use_case_id: str = Field(min_length=1)
    use_case_name: str = Field(min_length=1)
    description: str = ""

    source_files: list[SourceFile] = Field(default_factory=list)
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
