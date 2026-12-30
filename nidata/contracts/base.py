"""Base classes for contracts.

A contract is a typed handoff between two parts of the system. Unknown fields
are rejected, so a producer cannot add a field without changing the contract,
its version, and its published schema.
"""

from __future__ import annotations

from typing import ClassVar

from pydantic import BaseModel, ConfigDict


class Contract(BaseModel):
    """A published contract. Each subclass sets ``contract_version``."""

    model_config = ConfigDict(extra="forbid")

    contract_version: ClassVar[str] = "1.0.0"

    @classmethod
    def json_schema(cls) -> dict:
        """The JSON Schema for this contract, with its version stamped in."""
        schema = cls.model_json_schema()
        schema["x-contract-version"] = cls.contract_version
        return schema


class Part(BaseModel):
    """A nested piece of a contract. Strict, but not published on its own."""

    model_config = ConfigDict(extra="forbid")
