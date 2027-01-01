"""Governance facts recorded at intake, and the gap report a policy check returns.

Every field here records what the requester said. Nothing in this module
decides whether a use case is permitted under a privacy law, a research rule
or an agreement. Those calls belong to the office that manages the source
data, the privacy office and the ethics board of the domain. Where a field
names who made a call, the platform stores the name and does not check it.

The block holds what every domain records: who is asking, who is responsible,
the classification, the agreements, the tier and the dates. What differs by
domain (education records, an IRB decision, a matter number, a regulator) is a
domain fact, declared by the active pack in its ``facts.yaml`` and recorded in
``domain_facts`` (ADR 0018).

Almost everything is optional, because nothing blocks a prototype: a use case
with an empty governance block is a valid Sandbox use case with advisory gaps.
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum
from typing import Any

from pydantic import Field, model_validator

from delivery.contracts.base import Contract, Part
from delivery.contracts.risk_profile import RiskProfile
from delivery.contracts.severity import Severity
from delivery.domains import active_pack_id
from delivery.domains.facts import FactError, load_facts

# --- who --------------------------------------------------------------------


class Requestor(Part):
    """Who is asking. Their role in the organization is a domain fact."""

    name: str = Field(min_length=1)
    unit: str = ""
    access_end_date: date | None = Field(
        default=None,
        description=(
            "When a fellow should stop working with the data. The platform grants "
            "and removes no access."
        ),
    )


class Person(Part):
    name: str = Field(min_length=1)
    email: str = ""
    is_group: bool = Field(
        default=False, description="True when this is a team or shared mailbox, not one person."
    )


# --- what the data is ----------------------------------------------------------


class Classification(StrEnum):
    PUBLIC = "PUBLIC"
    INTERNAL = "INTERNAL"
    CONFIDENTIAL = "CONFIDENTIAL"
    RESTRICTED = "RESTRICTED"


class DeidentificationLevel(StrEnum):
    IDENTIFIED = "identified"
    CODED = "coded"
    LIMITED_DATA_SET = "limited_data_set"
    DEIDENTIFIED = "deidentified"
    AGGREGATE = "aggregate"


# --- agreements -------------------------------------------------------------------


class DataUseAgreement(Part):
    reference: str = Field(min_length=1)
    provider: str = ""
    expiry: date | None = None


# --- the block on the intake -------------------------------------------------------


class Tier(StrEnum):
    SANDBOX = "sandbox"
    MANAGED = "managed"
    EXPIRED = "expired"


class Governance(Part):
    tier: Tier = Tier.SANDBOX
    submitted_on: date | None = None

    requestor: Requestor | None = None
    owner: Person | None = None
    backup_owner: Person | None = None
    technical_contact: Person | None = None

    classification: Classification | None = None
    deidentification_level: DeidentificationLevel | None = None
    deidentification_determined_by: str | None = None
    data_subjects: list[str] = Field(default_factory=list)

    agreements: list[DataUseAgreement] = Field(default_factory=list)

    project_end_date: date | None = None
    fund_account: str | None = None
    storage_estimate_gb: float | None = Field(default=None, ge=0)

    domain: str = Field(
        default="",
        description=(
            "The pack whose facts are recorded below. Set when any fact is, and it must be "
            "the active pack."
        ),
    )
    domain_facts: dict[str, str | date | None] = Field(
        default_factory=dict,
        description=(
            "Answers to the active pack's facts.yaml, by fact id. A choice holds one of "
            "its option values, a date holds a date, text holds text."
        ),
    )

    @model_validator(mode="before")
    @classmethod
    def _move_pre_d4_fields_into_facts(cls, data: Any) -> Any:
        """A stored intake written before D4 names education fields on the block."""
        if isinstance(data, dict) and not data.get("domain_facts"):
            if any(fact.was for fact in load_facts().facts):
                return load_facts().migrate(data)
        return data

    @model_validator(mode="after")
    def _facts_belong_to_the_active_pack(self) -> Governance:
        pack_id = active_pack_id()
        if self.domain and self.domain != pack_id:
            raise ValueError(
                f"the facts were recorded for the {self.domain!r} pack and the active pack "
                f"is {pack_id!r}"
            )
        try:
            coerced = load_facts().coerce_all(self.domain_facts, "domain_facts")
        except FactError as error:
            raise ValueError(str(error)) from error
        self.domain_facts = {key: value for key, value in coerced.items() if value is not None}
        self.domain = pack_id if self.domain_facts else ""
        return self

    def fact(self, fact_id: str) -> str | date | None:
        """One recorded fact, or ``None`` when it is not recorded."""
        return self.domain_facts.get(fact_id)

    def earliest_expiry(self) -> date | None:
        """The first date on which something this project relies on lapses.

        The agreements' expiry dates and the active pack's expiry facts are
        read together, so the same column means the same thing in every
        domain: in education the ethics approval or a data use agreement, in
        legal or finance the agreement alone until a pack marks a date fact.
        ``None`` when nothing recorded expires.
        """
        dates = [agreement.expiry for agreement in self.agreements if agreement.expiry]
        for fact in load_facts().expiry_facts():
            value = self.fact(fact.id)
            if isinstance(value, date):
                dates.append(value)
        return min(dates) if dates else None


# --- the gap report -----------------------------------------------------------------


class Group(StrEnum):
    """Which part of the review page a gap belongs on."""

    ETHICS_AND_PRIVACY = "ethics_and_privacy"
    DATA_DESIGN = "data_design"


class Gap(Part):
    check: str
    group: Group
    severity: Severity
    title: str
    issue: str
    guidance: str


class GapReport(Contract):
    """What a policy check found.

    ``ready_for_promotion`` means no blocking gap was recorded on the date
    shown. It is not a clearance and does not mean the data may be shared.
    """

    contract_version = "3.0.0"

    use_case_id: str
    tier: Tier
    evaluated_on: date
    policy_version: int
    ready_for_promotion: bool
    gaps: list[Gap]
    risk_profile: RiskProfile = Field(
        description="The settings this report was held to and the answers that set them."
    )

    @property
    def blocking(self) -> list[Gap]:
        return [gap for gap in self.gaps if gap.severity is Severity.BLOCKS_PROMOTION]

    @property
    def advisory(self) -> list[Gap]:
        return [gap for gap in self.gaps if gap.severity is Severity.ADVISORY]
