"""Profile an uploaded CSV or Excel extract.

A profile is what the intake needs to know about a file: its tables, each
column's name and inferred type, how often it is empty, how many distinct
values it holds, and whether it could be a key. The file is read in memory and
nothing of its content is kept: a profile holds counts, never values.

For join hints a column carries digests of its values. They are salted with a
value made when the process starts, so they mean nothing outside it, and they
are never written to the intake.
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
import secrets
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, time
from itertools import combinations
from pathlib import PurePath
from typing import Any

from delivery.governance import classify_column
from delivery.governance.classification import GOVERNMENT_ID

CSV = "csv"
EXCEL = "xlsx"
_FORMATS = {".csv": CSV, ".tsv": CSV, ".txt": CSV, ".xlsx": EXCEL, ".xlsm": EXCEL}

# A column whose values look like this is suggested as a government identifier
# whatever it is called.
_SSN = re.compile(r"^\d{3}-\d{2}-\d{4}$")
_VALUE_MATCH_SHARE = 0.8
_JOIN_OVERLAP = 0.5
_DIGEST_CAP = 50_000
# The whole file is read into memory, so a very large one is refused.
MAX_BYTES = 100 * 1024 * 1024

_SALT = secrets.token_bytes(16)

_INT = re.compile(r"^-?(0|[1-9]\d*)$")  # a leading zero marks a code, not a number
_DECIMAL = re.compile(r"^-?(0|[1-9]\d*)\.(\d+)$")
_BOOLEANS = {"true", "false", "yes", "no"}
_INT32 = 2**31 - 1
_US_DATE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")


class ProfileError(ValueError):
    """The file cannot be profiled. The message names the file."""


@dataclass(frozen=True)
class ColumnProfile:
    name: str
    data_type: str
    null_rate: float
    distinct_count: int
    candidate_key: bool
    suggestion: str  # a sensitivity type code, or empty
    digests: frozenset[bytes] = field(default=frozenset(), repr=False, compare=False)


@dataclass(frozen=True)
class TableProfile:
    table_name: str
    row_count: int
    columns: tuple[ColumnProfile, ...]
    problems: tuple[str, ...] = ()


@dataclass(frozen=True)
class FileProfile:
    file_name: str
    format: str
    sha256: str
    size_bytes: int
    tables: tuple[TableProfile, ...]

    @property
    def problems(self) -> list[str]:
        return [problem for table in self.tables for problem in table.problems]


@dataclass(frozen=True)
class JoinHint:
    """Two tables share a column name and enough of its values to be worth a look."""

    left_table: str
    right_table: str
    column: str
    overlap: float  # share of the smaller side's distinct values found in the other


# --- names -------------------------------------------------------------------------------


def _identifier(text: str, fallback: str) -> str:
    name = re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")
    return name or fallback


def _headers(raw: Sequence[Any]) -> tuple[list[str], list[str]]:
    """A column name for each header cell, and what had to be repaired.

    A name is the header in lower case with every run of other characters
    replaced by ``_``, so it is safe to use as a column name. A repeated name
    gets the first free suffix that no other header uses, so ``id,id,id_2``
    becomes ``id,id_3,id_2`` and no two columns share a name.
    """
    headers = [str(cell).strip() if cell is not None else "" for cell in raw]
    cleaned = [_identifier(header, "") for header in headers]
    reserved = {name for name in cleaned if name}
    names: list[str] = []
    problems: list[str] = []
    used: set[str] = set()
    next_suffix: dict[str, int] = {}  # per name, so many repeats stay one pass
    for position, (header, name) in enumerate(zip(headers, cleaned, strict=True), 1):
        if not name:
            name = f"column_{position}"
            problems.append(f"Column {position} has no header. It is named {name}.")
        if name in used:
            suffix = next_suffix.get(name, 2)
            while f"{name}_{suffix}" in used or f"{name}_{suffix}" in reserved:
                suffix += 1
            next_suffix[name] = suffix + 1
            renamed = f"{name}_{suffix}"
            problems.append(
                f"The header {header!r} appears more than once. One is named {renamed}."
            )
            name = renamed
        used.add(name)
        names.append(name)
    return names, problems


# --- types -------------------------------------------------------------------------------


def _is_date(text: str) -> bool:
    if match := _US_DATE.match(text):
        month, day, year = (int(part) for part in match.groups())
        try:
            date(year, month, day)
        except ValueError:
            return False
        return True
    if len(text) != 10:
        return False
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True


def _is_timestamp(text: str) -> bool:
    if len(text) <= 10:
        return False
    try:
        datetime.fromisoformat(text)
    except ValueError:
        return False
    return True


def infer_type(values: Sequence[str]) -> str:
    """The narrowest type every non-empty value fits. Anything mixed is text."""
    if not values:
        return "VARCHAR"
    if all(value.lower() in _BOOLEANS for value in values):
        return "BOOLEAN"
    if all(_INT.match(value) for value in values):
        return "BIGINT" if any(abs(int(value)) > _INT32 for value in values) else "INT"
    if all(_INT.match(value) or _DECIMAL.match(value) for value in values):
        scale = max(len(m.group(2)) for value in values if (m := _DECIMAL.match(value)))
        whole = max(len(value.lstrip("-").split(".")[0]) for value in values)
        return f"DECIMAL({min(whole + scale, 38)},{scale})"
    if all(_is_date(value) for value in values):
        return "DATE"
    if all(_is_timestamp(value) or _is_date(value) for value in values):
        return "TIMESTAMP"
    return "VARCHAR"


# --- one table -----------------------------------------------------------------------------


def _digest(value: str) -> bytes:
    return hashlib.blake2b(value.strip().lower().encode(), key=_SALT, digest_size=8).digest()


def _suggestion(name: str, values: Sequence[str]) -> str:
    # The values come first: a column named like a student identifier that holds
    # Social Security numbers is a government identifier, and must be left out.
    matching = sum(1 for value in values if _SSN.match(value))
    if values and matching / len(values) >= _VALUE_MATCH_SHARE:
        return GOVERNMENT_ID
    suggested = classify_column(name)
    return suggested.code if suggested is not None else ""


def _profile_table(table_name: str, header: Sequence[Any], rows: list[list[str]]) -> TableProfile:
    names, problems = _headers(header)
    width = len(names)
    rows = [row for row in rows if any(row)]  # a line of nothing is not a record
    if any(len(row) > width for row in rows):
        problems.append("Some rows have more values than headers. The extras are ignored.")

    columns = []
    for position, name in enumerate(names):
        values = [row[position] for row in rows if position < len(row) and row[position]]
        blank_header = name == f"column_{position + 1}"
        if blank_header and not values and position == width - 1:
            problems = [p for p in problems if not p.startswith(f"Column {position + 1} has")]
            problems.append(f"Column {position + 1} is empty with no header. It is left out.")
            continue
        distinct = set(values)
        columns.append(
            ColumnProfile(
                name=name,
                data_type=infer_type(values),
                null_rate=round(1 - len(values) / len(rows), 4) if rows else 0.0,
                distinct_count=len(distinct),
                candidate_key=bool(rows) and len(values) == len(rows) == len(distinct),
                # The header as written: camelCase splits before lower-casing.
                suggestion=_suggestion(str(header[position] or name), values),
                digests=frozenset(_digest(value) for value in sorted(distinct)[:_DIGEST_CAP]),
            )
        )
    if not rows:
        problems.append("There are no data rows, so every column is read as text.")
    return TableProfile(table_name, len(rows), tuple(columns), tuple(problems))


# --- readers -------------------------------------------------------------------------------


def _csv_rows(file_name: str, data: bytes) -> tuple[list[list[str]], list[str]]:
    problems = []
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252", errors="replace")
        problems.append("The file is not UTF-8. It was read as Windows-1252.")
    try:
        dialect: Any = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    try:
        rows = [[cell.strip() for cell in row] for row in csv.reader(io.StringIO(text), dialect)]
    except csv.Error as error:
        raise ProfileError(f"{file_name} could not be read as delimited text: {error}") from error
    return rows, problems


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, datetime):
        return value.date().isoformat() if value.time() == time(0) else value.isoformat(sep=" ")
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _sheets(file_name: str, data: bytes) -> list[tuple[str, list[list[str]]]]:
    try:
        from openpyxl import load_workbook
    except ImportError as error:  # pragma: no cover - the image installs openpyxl
        raise ProfileError(f"{file_name}: reading Excel files needs openpyxl.") from error
    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception as error:  # openpyxl raises several unrelated types for a bad file
        raise ProfileError(f"{file_name} could not be read as an Excel workbook.") from error
    try:
        return [
            (sheet.title, [[_cell(value) for value in row] for row in rows])
            for sheet in workbook.worksheets
            for rows in [sheet.iter_rows(values_only=True)]
        ]
    finally:
        workbook.close()


def profile_file(file_name: str, data: bytes) -> FileProfile:
    """Profile a CSV or Excel file. Raises ``ProfileError`` naming the file."""
    path = PurePath(file_name)
    file_format = _FORMATS.get(path.suffix.lower())
    if file_format is None:
        raise ProfileError(f"{file_name} is not a CSV or Excel file.")
    if len(data) > MAX_BYTES:
        raise ProfileError(
            f"{file_name} is larger than {MAX_BYTES // (1024 * 1024)} MB. Upload a sample of it."
        )
    if not data.strip():
        raise ProfileError(f"{file_name} is empty.")

    stem = _identifier(path.stem, "extract")
    tables = []
    if file_format == CSV:
        rows, problems = _csv_rows(file_name, data)
        rows = rows[next((i for i, row in enumerate(rows) if any(row)), len(rows)) :]
        if rows:
            table = _profile_table(stem, rows[0], rows[1:])
            tables.append(
                TableProfile(
                    table.table_name, table.row_count, table.columns, (*problems, *table.problems)
                )
            )
    else:
        sheets = [(title, rows) for title, rows in _sheets(file_name, data) if any(map(any, rows))]
        for title, rows in sheets:
            rows = rows[next(i for i, row in enumerate(rows) if any(row)) :]
            name = stem if len(sheets) == 1 else _identifier(title, stem)
            tables.append(_profile_table(name, rows[0], rows[1:]))
    if not tables:
        raise ProfileError(f"{file_name} is empty.")
    return FileProfile(
        file_name=path.name,
        format=file_format,
        sha256=hashlib.sha256(data).hexdigest(),
        size_bytes=len(data),
        tables=tuple(tables),
    )


# --- across files ----------------------------------------------------------------------------


def join_hints(tables: Iterable[TableProfile]) -> list[JoinHint]:
    """Columns two tables share by name and by value. Advisory only."""
    hints = []
    for left, right in combinations(list(tables), 2):
        theirs = {column.name: column for column in right.columns}
        for column in left.columns:
            other = theirs.get(column.name)
            if other is None or not column.digests or not other.digests:
                continue
            shared = len(column.digests & other.digests)
            overlap = shared / min(len(column.digests), len(other.digests))
            if overlap >= _JOIN_OVERLAP:
                hints.append(
                    JoinHint(
                        left.table_name, right.table_name, column.name, round(overlap, 2)
                    )
                )
    return hints
