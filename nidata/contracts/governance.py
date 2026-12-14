"""Governance facts recorded at intake, and the gap report a policy check returns.

Every field here records what the requester said. Nothing in this module
decides whether a use case is permitted under FERPA, the Common Rule or an
agreement. Those calls belong to the data owner, the privacy office and the
IRB.

Almost everything is optional, because nothing blocks a prototype: a use case
with an empty governance block is a valid Sandbox use case with advisory gaps.
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum

from pydantic import Field, model_validator

from nidata.contracts.base import Contract, Part

# --- who --------------------------------------------------------------------


class RequestorRole(StrEnum):
    PI = "pi"
    INSTITUTIONAL_RESEARCHER = "institutional_researcher"
    ADMINISTRATIVE_UNIT = "administrative_unit"
    STUDENT_FELLOW = "student_fellow"


class Requestor(Part):
    name: str = Field(min_length=1)
    role: RequestorRole
    unit: str = ""
    sponsoring_faculty: str | None = Field(
        default=None, description="Required when the requestor is a student fellow."
    )
    access_end_date: date | None = Field(
        default=None, description="When a fellow's access ends, usually the end of a term."
    )

    @model_validator(mode="after")
    def _fellow_needs_a_sponsor(self) -> Requestor:
        sponsor = (self.sponsoring_faculty or "").strip()
        if self.role is RequestorRole.STUDENT_FELLOW and not sponsor:
            raise ValueError("a student fellow must name a sponsoring faculty member")
        return self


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


class Answer(StrEnum):
    """A yes or no question the requester may not be able to answer yet."""

    YES = "yes"
    NO = "no"
    UNSURE = "unsure"


# --- ethics and agreements -------------------------------------------------------


class IrbDetermination(StrEnum):
    APPROVED_WITH_EXPIRY = "approved_with_expiry"
    APPROVED_NO_CONTINUING_REVIEW = "approved_no_continuing_review"
    EXEMPT = "exempt"
    NOT_HUMAN_SUBJECTS_RESEARCH = "not_human_subjects_research"


class Ethics(Part):
    human_subjects: Answer = Answer.UNSURE
    irb_protocol: str | None = None
    irb_determination: IrbDetermination | None = None
    irb_expiry: date | None = Field(
        default=None,
        description="Only an approval with continuing review has one. Exempt studies do not.",
    )
    funder: str | None = None
    award_number: str | None = None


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
    data_subjects: list[str] = Field(default_factory=list)
    contains_education_records: Answer = Answer.UNSURE

    ethics: Ethics = Field(default_factory=Ethics)
    agreements: list[DataUseAgreement] = Field(default_factory=list)

    project_end_date: date | None = None
    fund_account: str | None = None
    storage_estimate_gb: float | None = Field(default=None, ge=0)


# --- the gap report -----------------------------------------------------------------


class Severity(StrEnum):
    ADVISORY = "advisory"
    BLOCKS_PROMOTION = "blocks_promotion"


class Gap(Part):
    check: str
    severity: Severity
    title: str
    issue: str
    guidance: str


class GapReport(Contract):
    """What a policy check found. ``ready_for_promotion`` is false if anything blocks."""

    contract_version = "1.0.0"

    use_case_id: str
    tier: Tier
    evaluated_on: date
    policy_version: int
    ready_for_promotion: bool
    gaps: list[Gap]

    @property
    def blocking(self) -> list[Gap]:
        return [gap for gap in self.gaps if gap.severity is Severity.BLOCKS_PROMOTION]

    @property
    def advisory(self) -> list[Gap]:
        return [gap for gap in self.gaps if gap.severity is Severity.ADVISORY]
