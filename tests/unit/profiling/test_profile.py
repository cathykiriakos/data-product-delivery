"""Profiling an uploaded extract: names, types, keys, problems and join hints."""

from __future__ import annotations

import io
from pathlib import Path

import pytest

from delivery.governance import flag_column
from delivery.profiling import ProfileError, column_rows, join_hints, profile_file
from delivery.profiling.profile import _headers, infer_type

MESSY = Path(__file__).resolve().parents[2] / "fixtures" / "messy"


def _profile(name: str):
    return profile_file(name, (MESSY / name).read_bytes())


def _table(text: str, name: str = "extract.csv"):
    (table,) = profile_file(name, text.encode()).tables
    return table


def _column(table, name: str):
    return next(column for column in table.columns if column.name == name)


# --- a clean file ------------------------------------------------------------------------


def test_csv_with_a_header_yields_one_table_with_a_typed_column_per_header():
    (table,) = _profile("registrar_students.csv").tables

    assert (table.table_name, table.row_count, table.problems) == ("registrar_students", 40, ())
    assert {column.name: column.data_type for column in table.columns} == {
        "student_id": "VARCHAR",
        "netid": "VARCHAR",
        "first_name": "VARCHAR",
        "last_name": "VARCHAR",
        "date_of_birth": "DATE",
        "entry_term": "VARCHAR",
        "cumulative_gpa": "DECIMAL(3,2)",
        "credits_earned": "INT",
        "is_first_generation": "BOOLEAN",
        "enrolled_on": "DATE",
    }


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        (["1", "20", "-3"], "INT"),
        (["1", "3000000000"], "BIGINT"),
        (["1", "2.50", "10.125"], "DECIMAL(5,3)"),
        (["00123", "00456"], "VARCHAR"),  # a leading zero marks a code
        (["2026-01-31", "12/5/2026"], "DATE"),
        (["2026-13-01"], "VARCHAR"),
        (["2026-01-31 08:00:00", "2026-02-01"], "TIMESTAMP"),
        (["yes", "No", "TRUE"], "BOOLEAN"),
        (["1", "n/a"], "VARCHAR"),
        ([], "VARCHAR"),
    ],
)
def test_the_inferred_type_is_the_narrowest_every_value_fits(values, expected):
    assert infer_type(values) == expected


def test_null_rate_and_distinct_count_come_from_the_values():
    table = _table("id,note\n1,a\n2,\n3,a\n4,\n")

    note = _column(table, "note")
    assert (note.null_rate, note.distinct_count) == (0.5, 1)


def test_a_unique_column_with_no_gaps_is_a_candidate_key_and_others_are_not():
    table = _table("id,term,email\n1,FA,a@x.edu\n2,FA,\n3,SP,c@x.edu\n")

    assert _column(table, "id").candidate_key is True
    assert _column(table, "term").candidate_key is False  # repeats
    assert _column(table, "email").candidate_key is False  # unique, but has a gap


# --- a messy file ------------------------------------------------------------------------


def test_blank_and_repeated_headers_and_a_trailing_empty_column_are_repaired_and_reported():
    (table,) = _profile("Advising Contacts.csv").tables

    assert table.table_name == "advising_contacts"
    assert table.row_count == 20  # the line of empty cells is not a record
    assert [column.name for column in table.columns] == [
        "student_id",
        "advisor",
        "column_3",
        "contact_date",
        "advisor_2",
        "ref",
    ]
    assert table.problems == (
        "Column 3 has no header. It is named column_3.",
        "The header 'Advisor' appears more than once. One is named advisor_2.",
        "Column 7 is empty with no header. It is left out.",
    )
    assert _column(table, "contact_date").data_type == "DATE"


def test_a_repaired_header_never_takes_a_name_another_header_already_has():
    table = _table("id,id,id_2\n1,2,3\n")

    assert [column.name for column in table.columns] == ["id", "id_3", "id_2"]
    assert table.problems == ("The header 'id' appears more than once. One is named id_3.",)


def test_many_repeats_of_one_header_get_unique_names_in_one_pass():
    names, _ = _headers(["id"] * 5000 + ["id_2"])

    assert len(set(names)) == len(names) == 5001
    assert names[:3] == ["id", "id_3", "id_4"] and names[-1] == "id_2"


def test_a_blank_header_never_takes_the_name_of_a_column_called_column_n():
    table = _table(",column_1\n1,2\n")

    assert len({column.name for column in table.columns}) == 2


def test_a_file_that_is_not_utf8_is_read_and_says_so():
    table = profile_file("names.csv", "id,name\n1,Zoë\n".encode("cp1252")).tables[0]

    assert table.row_count == 1
    assert table.problems == ("The file is not UTF-8. It was read as Windows-1252.",)


def test_a_header_with_no_rows_profiles_as_text_and_says_so():
    table = _table("id,name\n")

    assert table.row_count == 0
    assert {column.data_type for column in table.columns} == {"VARCHAR"}
    assert not any(column.candidate_key for column in table.columns)
    assert table.problems == ("There are no data rows, so every column is read as text.",)


@pytest.mark.parametrize("data", [b"", b"  \n\n", b",,,\n,,\n"])
def test_an_empty_file_is_rejected_by_name(data):
    with pytest.raises(ProfileError, match=r"^term_grades\.csv is empty\.$"):
        profile_file("term_grades.csv", data)


def test_a_file_of_another_kind_is_rejected_by_name():
    with pytest.raises(ProfileError, match=r"^notes\.pdf is not a CSV or Excel file\.$"):
        profile_file("notes.pdf", b"%PDF")


def test_a_file_over_the_size_limit_is_rejected_by_name(monkeypatch):
    monkeypatch.setattr("delivery.profiling.profile.MAX_BYTES", 10)

    with pytest.raises(ProfileError, match=r"^big\.csv is larger than 0 MB"):
        profile_file("big.csv", b"id,name\n1,a\n")


def test_a_file_that_is_not_a_workbook_is_rejected_by_name():
    with pytest.raises(ProfileError, match="grades.xlsx could not be read"):
        profile_file("grades.xlsx", b"not a workbook")


# --- sensitivity suggestions -------------------------------------------------------------


def test_a_name_gives_a_sensitivity_suggestion():
    (table,) = _profile("registrar_students.csv").tables

    assert _column(table, "netid").suggestion == "STUDENT_ID"
    assert _column(table, "date_of_birth").suggestion == "DATE_OF_BIRTH"
    assert _column(table, "entry_term").suggestion == ""


def test_a_camel_case_header_is_classified_as_written():
    table = _table("dateOfBirth,x\n2001-02-03,1\n")

    assert _column(table, "dateofbirth").suggestion == "DATE_OF_BIRTH"


def test_values_shaped_like_a_government_identifier_are_suggested_whatever_the_name():
    (table,) = _profile("Advising Contacts.csv").tables

    assert _column(table, "ref").suggestion == "GOVERNMENT_ID"
    assert _column(table, "advisor").suggestion == ""


def test_values_shaped_like_a_government_identifier_win_over_a_student_identifier_name():
    table = _table("student_id,term\n123-45-6789,F26\n987-65-4321,F26\n")

    assert _column(table, "student_id").suggestion == "GOVERNMENT_ID"


def test_a_government_identifier_named_like_a_student_identifier_is_left_out_of_the_design():
    profile = profile_file("extract.csv", b"student_id,term\n123-45-6789,F26\n987-65-4321,F26\n")
    (row,) = [row for row in column_rows(profile) if row["column_name"] == "student_id"]

    flag = flag_column(row)

    assert row["profiled_type"] == "GOVERNMENT_ID"
    assert (flag.code, flag.strategy.value, flag.decided) == ("GOVERNMENT_ID", "REMOVE", False)


# --- Excel -----------------------------------------------------------------------------------


def _workbook(sheets: dict[str, list[list]]) -> bytes:
    openpyxl = pytest.importorskip("openpyxl")
    workbook = openpyxl.Workbook()
    workbook.remove(workbook.active)
    for title, rows in sheets.items():
        sheet = workbook.create_sheet(title)
        for row in rows:
            sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def test_a_workbook_with_two_sheets_yields_two_tables():
    from datetime import datetime

    data = _workbook(
        {
            "Students": [["student_id", "gpa"], ["S1", 3.5], ["S2", 2.75]],
            "Term Grades": [
                ["student_id", "graded_on", "passed"],
                ["S1", datetime(2026, 5, 1), True],
                ["S2", datetime(2026, 5, 2), False],
            ],
            "Empty": [],
        }
    )

    profile = profile_file("Registrar Export.xlsx", data)

    assert [(t.table_name, t.row_count) for t in profile.tables] == [
        ("students", 2),
        ("term_grades", 2),
    ]
    grades = profile.tables[1]
    assert [column.data_type for column in grades.columns] == ["VARCHAR", "DATE", "BOOLEAN"]
    assert _column(profile.tables[0], "gpa").data_type == "DECIMAL(3,2)"


def test_a_workbook_with_one_sheet_is_named_after_the_file():
    profile = profile_file("survey.xlsx", _workbook({"Sheet1": [["id"], [1], [2]]}))

    assert [table.table_name for table in profile.tables] == ["survey"]
    assert profile.tables[0].columns[0].data_type == "INT"


# --- the file as a whole ---------------------------------------------------------------------


def test_the_checksum_is_of_the_bytes_and_the_same_file_gives_the_same_one():
    data = (MESSY / "retention_survey.csv").read_bytes()

    first, second = profile_file("retention_survey.csv", data), profile_file("copy.csv", data)

    assert first.sha256 == second.sha256 and len(first.sha256) == 64
    assert first.size_bytes == len(data)
    assert profile_file("retention_survey.csv", data + b"31,S1031,,,,\n").sha256 != first.sha256


def test_a_profile_holds_no_value_from_the_file():
    profile = _profile("registrar_students.csv")

    assert "First1" not in repr(profile) and "S1001" not in repr(profile)


# --- join hints ------------------------------------------------------------------------------


def test_two_files_sharing_a_column_with_overlapping_values_give_a_join_hint():
    tables = [
        _profile("registrar_students.csv").tables[0],
        _profile("retention_survey.csv").tables[0],
        _profile("Advising Contacts.csv").tables[0],
    ]

    hints = join_hints(tables)

    assert {(h.left_table, h.right_table, h.column, h.overlap) for h in hints} == {
        ("registrar_students", "retention_survey", "student_id", 1.0),
        ("registrar_students", "advising_contacts", "student_id", 1.0),
        ("retention_survey", "advising_contacts", "student_id", 1.0),
    }


def test_a_shared_name_with_no_shared_values_gives_no_hint():
    left = _table("id,term\n1,FA\n2,SP\n", "left.csv")
    right = _table("id,term\n8,XX\n9,YY\n", "right.csv")

    assert join_hints([left, right]) == []
