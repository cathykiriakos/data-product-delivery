"""The two SQL targets, and everything that differs between them.

Quoting, qualified names, physical types and masking expressions are decided
here and nowhere else. Agents emit logical types and structured descriptions.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

from delivery.governance import MaskStrategy
from delivery.logical_types import BIGINT, BOOLEAN, DATE, DOUBLE, INT, STRING, TIMESTAMP
from delivery.platform import Platform, parse_platform

_DECIMAL = re.compile(r"^DECIMAL\((\d{1,2}),(\d{1,2})\)$")

REDACTED = "'[REDACTED]'"


class Dialect(StrEnum):
    POSTGRES = "postgres"
    DATABRICKS = "databricks"


def dialect_for(platform: str) -> Dialect:
    """The SQL dialect for a platform name. Raises ValueError for an unknown name."""
    return (
        Dialect.DATABRICKS if parse_platform(platform) is Platform.DATABRICKS else Dialect.POSTGRES
    )


_POSTGRES_TYPES = {
    STRING: "TEXT",
    INT: "INTEGER",
    BIGINT: "BIGINT",
    DOUBLE: "DOUBLE PRECISION",
    DATE: "DATE",
    TIMESTAMP: "TIMESTAMP",
    BOOLEAN: "BOOLEAN",
}


@dataclass(frozen=True)
class Target:
    """A dialect plus, on Databricks, the catalog every name is qualified with."""

    dialect: Dialect
    catalog: str | None = None

    @classmethod
    def for_platform(cls, platform: str, catalog: str = "delivery_dev") -> Target:
        dialect = dialect_for(platform)
        return cls(dialect, catalog if dialect is Dialect.DATABRICKS else None)

    @property
    def is_databricks(self) -> bool:
        return self.dialect is Dialect.DATABRICKS

    @property
    def placeholder(self) -> str:
        """The parameter marker the dialect's DB-API driver expects.

        The PostgreSQL driver takes ``%s``. The Databricks SQL connector and
        Spark take positional ``?``. Parameters are always passed as a sequence.
        """
        return "?" if self.is_databricks else "%s"

    def quote(self, name: str) -> str:
        """An identifier, always quoted, so reserved words and odd names are safe."""
        if self.is_databricks:
            return "`" + name.replace("`", "``") + "`"
        return '"' + name.replace('"', '""') + '"'

    def schema(self, schema: str) -> str:
        parts = [self.catalog, schema] if self.catalog else [schema]
        return ".".join(self.quote(part) for part in parts)

    def table(self, schema: str, name: str) -> str:
        return f"{self.schema(schema)}.{self.quote(name)}"

    def literal(self, text: str) -> str:
        """A string literal with its quotes escaped for the dialect."""
        if self.is_databricks:
            return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"
        return "'" + text.replace("'", "''") + "'"

    def physical_type(self, logical: str) -> str:
        """The column type to write for a logical type."""
        if self.is_databricks:
            return logical
        match = _DECIMAL.match(logical)
        if match:
            return f"NUMERIC({match.group(1)},{match.group(2)})"
        return _POSTGRES_TYPES[logical]

    @property
    def text_type(self) -> str:
        return self.physical_type(STRING)

    def mask(self, strategy: MaskStrategy, column: str, logical: str) -> str:
        """The expression that replaces a sensitive column in a masked view.

        ``column`` is the quoted column name. A date can only be reduced to its
        year when the column really is a date, so anything else is redacted.
        """
        as_text = f"CAST({column} AS {self.text_type})"
        if strategy is MaskStrategy.HASH:
            return f"sha2({as_text}, 256)" if self.is_databricks else f"md5({as_text})"
        if strategy is MaskStrategy.LAST4:
            if self.is_databricks:
                return f"concat('***', right({as_text}, 4))"
            return f"'***' || RIGHT({as_text}, 4)"
        if strategy is MaskStrategy.YEAR_ONLY and logical in (DATE, TIMESTAMP):
            return f"EXTRACT(YEAR FROM {column})"
        return REDACTED
