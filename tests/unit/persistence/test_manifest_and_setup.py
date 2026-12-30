"""The table manifest, the rendered schema, the platform names, seeding and setup."""

from __future__ import annotations

import pytest
import sqlglot

from nidata.artifacts.dialect import Dialect, Target
from nidata.contracts import UseCaseIntake
from nidata.persistence import (
    InMemoryRepository,
    ReferenceValue,
    SchemaVersionMismatch,
    open_repository,
    render,
    seed,
    setup,
)
from nidata.persistence.manifest import load_manifest
from nidata.platform import Platform, parse_platform, resolve_platform

POSTGRES = Target(Dialect.POSTGRES)

# --- manifest and rendered schema ------------------------------------------------


def test_checked_in_schema_matches_the_manifest():
    assert render.stale() == [], "Run: python -m nidata.persistence.render"


def test_editing_the_manifest_without_rendering_is_detected(tmp_path, monkeypatch):
    stale_copy = tmp_path / "schema.sql"
    stale_copy.write_text(render.render_schema(POSTGRES).replace('"tier"', '"level"'), "utf-8")
    monkeypatch.setattr(render, "SCHEMA_FILES", {Dialect.POSTGRES: stale_copy})
    monkeypatch.setattr(render, "REPO_ROOT", tmp_path)

    assert render.stale() == ["schema.sql"]
    assert render.main(["--check"]) == 1


def test_missing_schema_file_is_stale(tmp_path, monkeypatch):
    monkeypatch.setattr(render, "SCHEMA_FILES", {Dialect.POSTGRES: tmp_path / "schema.sql"})
    monkeypatch.setattr(render, "REPO_ROOT", tmp_path)

    assert render.stale() == ["schema.sql"]


@pytest.mark.parametrize(
    "target",
    [POSTGRES, Target(Dialect.DATABRICKS, "lab")],
    ids=["postgres", "databricks"],
)
def test_every_schema_statement_parses(target):
    for statement in render.statements(target):
        tree = sqlglot.parse_one(statement, read=target.dialect.value)
        assert tree.key == "create", statement


def test_both_dialects_define_the_same_tables_and_columns():
    def shape(target):
        tables = {}
        for statement in render.statements(target)[1:]:
            tree = sqlglot.parse_one(statement, read=target.dialect.value)
            columns = [c.name for c in tree.find_all(sqlglot.exp.ColumnDef)]
            tables[tree.find(sqlglot.exp.Table).name] = columns
        return tables

    assert shape(POSTGRES) == shape(Target(Dialect.DATABRICKS, "lab"))


def test_manifest_holds_only_tables_the_code_uses():
    names = [table.name for table in load_manifest().tables]

    assert names == [
        "use_case",
        "run",
        "artifact",
        "sensitive_column",
        "lineage_node",
        "lineage_edge",
        "feedback",
        "quarantine_item",
        "reference_value",
        "schema_version",
    ]


def test_schema_has_no_approval_or_override_tables():
    schema = render.render_schema(POSTGRES).lower()

    for gone in ("approvals", "audit_log", "workflow_state", "override", "governance_approv"):
        assert gone not in schema
    assert "generated: do not edit" in schema


def test_schema_lives_in_its_own_namespace():
    script = render.render_schema(POSTGRES)

    assert 'CREATE SCHEMA IF NOT EXISTS "nidata";' in script
    assert script.count('CREATE TABLE IF NOT EXISTS "nidata".') == len(load_manifest().tables)


# --- platform names -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "platform"),
    [
        ("postgres", Platform.POSTGRES),
        ("postgresql", Platform.POSTGRES),
        ("standalone", Platform.POSTGRES),
        ("generic", Platform.POSTGRES),
        (" Standalone ", Platform.POSTGRES),
        ("databricks", Platform.DATABRICKS),
        ("DATABRICKS", Platform.DATABRICKS),
    ],
)
def test_every_legacy_platform_name_maps_to_one_of_two(name, platform):
    assert parse_platform(name) is platform


@pytest.mark.parametrize("name", ["snowflake", "", None])
def test_unknown_platform_name_is_an_error(name):
    with pytest.raises(ValueError, match="unknown platform"):
        parse_platform(name)


def test_platform_resolution_order():
    config = {"platform": {"type": "databricks"}}

    assert resolve_platform() is Platform.POSTGRES
    assert resolve_platform(config) is Platform.DATABRICKS
    assert resolve_platform(config, {"PLATFORM_TYPE": "standalone"}) is Platform.POSTGRES
    both = {"PLATFORM_TYPE": "standalone", "DEPLOYMENT_MODE": "databricks"}
    assert resolve_platform({}, both) is Platform.DATABRICKS


def test_no_repository_without_a_database_url():
    assert open_repository(env={}) is None
    assert open_repository(env={"DATABASE_URL": "  "}) is None
    assert open_repository(env={"DEPLOYMENT_MODE": "databricks", "DATABASE_URL": "x"}) is None


def test_postgres_repository_is_chosen_from_the_environment():
    repository = open_repository(env={"DATABASE_URL": "postgresql://u:p@localhost/db"})

    assert type(repository).__name__ == "PostgresRepository"
    assert repository.target.dialect is Dialect.POSTGRES


# --- seeding from CSV -------------------------------------------------------------------


def test_csv_folder_loads_as_a_valid_intake(seed_data_dir):
    data = seed.load_use_case_from_csv(seed_data_dir, "UC-CR-2026-001")

    intake = UseCaseIntake.model_validate(data)

    assert len(intake.source_tables) == 15
    assert len(intake.data_quality_rules) == 12


def test_column_rows_follow_their_tables(seed_data_dir):
    # Column files have no use_case_id. They belong through their table.
    data = seed.load_use_case_from_csv(seed_data_dir, "UC-CR-2026-001")

    table_ids = {table["source_table_id"] for table in data["source_tables"]}
    assert len(data["source_columns"]) == 90
    assert {column["source_table_id"] for column in data["source_columns"]} <= table_ids
    assert len(data["target_columns"]) == 49


def test_unknown_use_case_in_csv_folder_is_none(seed_data_dir, tmp_path):
    assert seed.load_use_case_from_csv(seed_data_dir, "UC-NOPE") is None
    assert seed.load_use_case_from_csv(tmp_path, "UC-CR-2026-001") is None
    assert seed.use_case_ids(seed_data_dir) == ["UC-CR-2026-001"]


def test_seed_command_stores_every_use_case(seed_data_dir, monkeypatch, capsys):
    repository = InMemoryRepository()
    monkeypatch.setattr(seed, "open_repository", lambda env: repository)

    assert seed.main(["--dir", str(seed_data_dir)]) == 0

    assert [s.use_case_id for s in repository.list_use_cases()] == ["UC-CR-2026-001"]
    assert "Stored UC-CR-2026-001" in capsys.readouterr().out


def test_seed_command_fails_without_a_database_or_a_use_case(seed_data_dir, monkeypatch, tmp_path):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert seed.main(["--dir", str(seed_data_dir)]) == 1

    monkeypatch.setattr(seed, "open_repository", lambda env: InMemoryRepository())
    assert seed.main(["--dir", str(tmp_path)]) == 1
    assert seed.main(["--dir", str(seed_data_dir), "--use-case-id", "UC-NOPE"]) == 1


# --- setup ------------------------------------------------------------------------------


def test_code_for_a_label():
    assert setup.code_for("School or College") == "SCHOOL_OR_COLLEGE"
    assert setup.code_for("Owner (PI or unit head)") == "OWNER_PI_OR_UNIT_HEAD"


def test_empty_pick_lists_are_seeded_from_config():
    repository = InMemoryRepository()
    config = {"reference_data": {"units": ["Lab", "Library"], "scd_types": []}}

    seeded = setup.seed_reference_lists(repository, config)

    assert seeded == ["units"]
    assert repository.list_reference("units") == [
        ReferenceValue("LAB", "Lab", 1),
        ReferenceValue("LIBRARY", "Library", 2),
    ]


def test_a_pick_list_someone_edited_is_left_alone():
    repository = InMemoryRepository()
    repository.replace_reference_list("units", [ReferenceValue("CUSTOM", "Our own unit", 1)])

    seeded = setup.seed_reference_lists(repository, {"reference_data": {"units": ["Lab"]}})

    assert seeded == []
    assert [v.code for v in repository.list_reference("units")] == ["CUSTOM"]


def test_shipped_config_seeds_university_units(repo_config):
    repository = InMemoryRepository()

    setup.seed_reference_lists(repository, repo_config)

    labels = [value.label for value in repository.list_reference("units")]
    assert "Institutional Research" in labels and "Registrar" in labels
    assert "Finance" not in labels and "Risk Management" not in labels
    assert [v.code for v in repository.list_reference("requestor_roles")] == [
        "PI",
        "INSTITUTIONAL_RESEARCHER",
        "ADMINISTRATIVE_UNIT",
        "STUDENT_FELLOW",
    ]


def test_setup_command_fails_without_a_database(monkeypatch, capsys):
    monkeypatch.delenv("DATABASE_URL", raising=False)

    assert setup.main([]) == 1
    assert "DATABASE_URL" in capsys.readouterr().out


def test_setup_command_applies_the_schema_and_seeds(
    monkeypatch, sqlite_repository, tmp_path, capsys
):
    config = tmp_path / "config.yaml"
    config.write_text("reference_data:\n  units: [Lab]\n", encoding="utf-8")
    monkeypatch.setattr(setup, "open_repository", lambda env: sqlite_repository)

    assert setup.main(["--config", str(config), "--environment", "standalone"]) == 0
    assert setup.main(["--config", str(config)]) == 0  # safe to run on every start

    assert [v.code for v in sqlite_repository.list_reference("units")] == ["LAB"]
    assert "Seeded pick lists: units" in capsys.readouterr().out


def _set_stored_version(repository, version: int) -> None:
    raw = repository.connection.raw()
    raw.execute('UPDATE nidata."schema_version" SET "version" = ?', (version,))
    raw.commit()


def test_setup_refuses_a_database_at_another_schema_version(
    monkeypatch, sqlite_repository, capsys
):
    _set_stored_version(sqlite_repository, 99)
    monkeypatch.setattr(setup, "open_repository", lambda env: sqlite_repository)

    with pytest.raises(SchemaVersionMismatch, match="--recreate"):
        sqlite_repository.apply_schema()
    assert setup.main([]) == 1
    assert "Schema setup stopped" in capsys.readouterr().out


def test_recreate_recovers_from_a_version_mismatch(monkeypatch, sqlite_repository):
    _set_stored_version(sqlite_repository, 99)
    monkeypatch.setattr(setup, "open_repository", lambda env: sqlite_repository)

    assert setup.main(["--recreate"]) == 0
    sqlite_repository.apply_schema()  # no longer raises
