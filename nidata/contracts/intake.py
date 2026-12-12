"""The use-case intake contract.

This is the dictionary the delivery pipeline reads today. The child collections
are rows as the wizard and the seed files supply them, so their items stay
open. Slice U5 adds the university governance fields and tightens the items.
"""

from __future__ import annotations

from typing import Any

from pydantic import ConfigDict, Field

from nidata.contracts.base import Contract

Row = dict[str, Any]


class UseCaseIntake(Contract):
    # Master-record columns beyond the three named here pass through untouched.
    model_config = ConfigDict(extra="allow")

    contract_version = "1.0.0"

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
