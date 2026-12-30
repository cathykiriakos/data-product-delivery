"""Logical types and the tolerant readers for intake rows."""

from __future__ import annotations

import pytest

from delivery.logical_types import is_logical_type, is_numeric, logical_type
from delivery.pipeline.intake_rows import as_bool, column_spec, column_specs, columns_of


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("VARCHAR", "STRING"),
        ("varchar(255)", "STRING"),
        ("text", "STRING"),
        ("longtext", "STRING"),
        ("CHAR(1)", "STRING"),
        ("STRING", "STRING"),
        ("INT", "INT"),
        ("integer", "INT"),
        ("smallint", "INT"),
        ("BIGINT", "BIGINT"),
        ("DATE", "DATE"),
        ("datetime", "TIMESTAMP"),
        ("timestamp with time zone", "TIMESTAMP"),
        ("BOOLEAN", "BOOLEAN"),
        ("float", "DOUBLE"),
        ("double precision", "DOUBLE"),
        ("DECIMAL(3,2)", "DECIMAL(3,2)"),
        ("numeric(10, 4)", "DECIMAL(10,4)"),
        ("DECIMAL", "DECIMAL(18,2)"),
        ("interval", "STRING"),
        ("geometry", "STRING"),
        ("", "STRING"),
        (None, "STRING"),
    ],
)
def test_source_type_maps_to_a_logical_type(source, expected):
    assert logical_type(source) == expected


def test_precision_and_scale_columns_are_used_for_decimals():
    assert logical_type("DECIMAL", "12", "3") == "DECIMAL(12,3)"
    assert logical_type("DECIMAL", "", "") == "DECIMAL(18,2)"


def test_every_mapping_result_is_a_logical_type():
    for source in ("varchar", "int", "numeric(9,2)", "whatever", "timestamp"):
        assert is_logical_type(logical_type(source))


def test_dialect_types_are_not_logical_types():
    for physical in ("TEXT", "VARCHAR(255)", "DOUBLE PRECISION", "NUMERIC(18,2)", "INTEGER"):
        assert not is_logical_type(physical)


def test_numeric_types():
    assert is_numeric("INT") and is_numeric("DECIMAL(18,2)") and is_numeric("DOUBLE")
    assert not is_numeric("STRING") and not is_numeric("DATE")


@pytest.mark.parametrize(
    ("value", "expected"),
    [(True, True), (False, False), ("true", True), ("false", False), ("N", False), ("", True)],
)
def test_as_bool_reads_csv_strings(value, expected):
    assert as_bool(value) is expected


def test_column_spec_reads_either_description_key():
    assert column_spec({"column_name": "A", "column_description": "from csv"})["comment"] == (
        "from csv"
    )
    assert column_spec({"column_name": "A", "description": "from wizard"})["comment"] == (
        "from wizard"
    )


def test_column_spec_lowercases_names_and_reads_nullability():
    row = {"column_name": "Student_ID", "data_type": "VARCHAR", "is_nullable": "false"}
    spec = column_spec(row)

    assert spec == {"name": "student_id", "type": "STRING", "nullable": False, "comment": ""}


def test_columns_are_matched_by_identifier_when_the_table_has_one():
    use_case = {
        "source_columns": [
            {"source_table_id": "ST-1", "column_name": "a"},
            {"source_table_id": "ST-2", "column_name": "b"},
        ]
    }

    assert [c["column_name"] for c in columns_of(use_case, {"source_table_id": "ST-1"})] == ["a"]


def test_columns_are_matched_by_table_name_when_there_are_no_identifiers(student_use_case):
    table = {"table_name": "enrollments"}

    names = [c["column_name"] for c in columns_of(student_use_case, table)]

    assert names[0] == "enrollment_id" and len(names) == 7


def test_target_table_columns_come_from_target_columns():
    use_case = {
        "source_columns": [{"source_table_id": "ST-1", "column_name": "src"}],
        "target_columns": [{"target_table_id": "TT-1", "column_name": "tgt"}],
    }

    assert [c["column_name"] for c in columns_of(use_case, {"target_table_id": "TT-1"})] == ["tgt"]


def test_a_table_with_no_identifier_and_no_name_has_no_columns():
    # Regression: comparing a missing identifier to a missing identifier once
    # attached every column in the intake to every such table.
    use_case = {"source_columns": [{"column_name": "orphan"}]}

    assert columns_of(use_case, {}) == []


def test_repeated_column_names_are_dropped():
    use_case = {
        "source_columns": [
            {"table_name": "t", "column_name": "ID"},
            {"table_name": "t", "column_name": "id"},
        ]
    }

    assert [c["name"] for c in column_specs(use_case, {"table_name": "t"})] == ["id"]
