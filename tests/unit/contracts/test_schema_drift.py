"""The schema files in docs/contracts match the models, in both directions."""

from __future__ import annotations

import json

from nidata.contracts import PUBLISHED, export


def test_committed_schemas_are_current():
    assert export.stale() == [], "Run: python -m nidata.contracts.export"


def test_check_mode_exit_codes(tmp_path):
    export.write(tmp_path)
    assert export.stale(tmp_path) == []

    name = "run_record"
    path = export.schema_path(name, tmp_path)
    schema = json.loads(path.read_text(encoding="utf-8"))
    schema["properties"].pop("input_hash")
    path.write_text(json.dumps(schema), encoding="utf-8")

    assert export.stale(tmp_path) == [name]


def test_missing_schema_file_is_stale(tmp_path):
    export.write(tmp_path)
    export.schema_path("use_case_intake", tmp_path).unlink()

    assert export.stale(tmp_path) == ["use_case_intake"]


def test_orphan_schema_file_is_reported(tmp_path):
    export.write(tmp_path)
    (tmp_path / "retired_contract.schema.json").write_text("{}", encoding="utf-8")

    assert export.stale(tmp_path) == ["retired_contract.schema.json"]


def test_one_schema_file_per_published_contract(tmp_path):
    export.write(tmp_path)

    assert {p.name for p in tmp_path.iterdir()} == {f"{name}.schema.json" for name in PUBLISHED}
