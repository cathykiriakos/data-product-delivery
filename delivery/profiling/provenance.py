"""The record kept about an uploaded file, and how it joins the intake.

The file itself is not kept. What stays is its name, its checksum, where it
came from and when, and which source tables were read from it. The checksum is
what makes two uploads the same file.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from delivery.governance import classify_column
from delivery.profiling.profile import FileProfile

Row = dict[str, Any]


def file_record(
    profile: FileProfile,
    profiled_on: date,
    supplier: str = "",
    received_on: str = "",
    agreement_reference: str = "",
) -> Row:
    """The provenance record for a profiled file, in the intake contract's shape."""
    record: Row = {
        "file_name": profile.file_name,
        "sha256": profile.sha256,
        "size_bytes": profile.size_bytes,
        "format": profile.format,
        "tables": [table.table_name for table in profile.tables],
        "row_count": sum(table.row_count for table in profile.tables),
        "profiled_on": profiled_on.isoformat(),
    }
    details = {
        "supplier": supplier.strip(),
        "received_on": received_on.strip(),
        "agreement_reference": agreement_reference.strip(),
    }
    record.update({key: value for key, value in details.items() if value})
    return record


def record_file(draft: Row, record: Row) -> bool:
    """Put a file record on the draft. Returns False when this file was already there.

    The same checksum is the same file, so it is recorded once, with the latest
    details. A file with a known name and a new checksum is a new version and
    takes the old record's place.
    """
    files = draft.setdefault("source_files", [])
    known = any(existing["sha256"] == record["sha256"] for existing in files)
    files[:] = [
        existing
        for existing in files
        if existing["sha256"] != record["sha256"] and existing["file_name"] != record["file_name"]
    ]
    files.append(record)
    return not known


def column_rows(profile: FileProfile) -> list[Row]:
    """Intake column rows for every table in a profile. Each value stays editable."""
    rows = []
    for table in profile.tables:
        key = next((column.name for column in table.columns if column.candidate_key), None)
        for column in table.columns:
            row: Row = {
                "table_name": table.table_name,
                "column_name": column.name,
                "data_type": column.data_type,
                "null_rate": column.null_rate,
                "distinct_count": column.distinct_count,
            }
            if column.name == key:
                row["is_primary_key"] = "true"
            # Recorded only when the cleaned name alone would not give it.
            by_name = classify_column(column.name)
            if column.suggestion and (by_name is None or by_name.code != column.suggestion):
                row["profiled_type"] = column.suggestion
            rows.append(row)
    return rows
