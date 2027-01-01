"""The Unity Catalog adapter, verified offline.

A fake connection records every statement the repository sends. The statements
are parsed in the Databricks dialect, and their shape is checked: catalog-
qualified names, ``?`` markers, ``USING DELTA``. No Databricks is reached. The
live check is the ``databricks`` parameter of the repository contract suite.
"""

from __future__ import annotations

from datetime import datetime

import pytest
import sqlglot
from sqlglot import exp

from delivery.artifacts.dialect import Dialect
from delivery.contracts import UseCaseIntake
from delivery.persistence import Repository, open_repository
from delivery.persistence.unity_catalog import (
    CATALOG_VARIABLE,
    HOST_VARIABLE,
    HTTP_PATH_VARIABLE,
    TOKEN_VARIABLE,
    UnityCatalogRepository,
    configured,
    server_hostname,
    spark_connection,
    warehouse_connection,
)

WAREHOUSE_ENV = {
    "DEPLOYMENT_MODE": "databricks",
    HOST_VARIABLE: "https://adb-123.4.azuredatabricks.net/",
    HTTP_PATH_VARIABLE: "/sql/1.0/warehouses/abc",
    TOKEN_VARIABLE: "dapi-secret",
    CATALOG_VARIABLE: "lab",
}


class RecordingCursor:
    def __init__(self, log: list[tuple[str, tuple]]):
        self._log = log

    def execute(self, sql: str, params: tuple = ()) -> None:
        self._log.append((sql, tuple(params)))

    def fetchall(self) -> list[tuple]:
        return []

    def close(self) -> None:
        return None


class RecordingConnection:
    def __init__(self, log: list[tuple[str, tuple]], events: list[str]):
        self._log = log
        self._events = events

    def cursor(self) -> RecordingCursor:
        return RecordingCursor(self._log)

    def commit(self) -> None:
        self._events.append("commit")

    def rollback(self) -> None:
        self._events.append("rollback")

    def close(self) -> None:
        self._events.append("close")


@pytest.fixture
def recorded():
    log: list[tuple[str, tuple]] = []
    events: list[str] = []
    repository = UnityCatalogRepository(
        lambda: RecordingConnection(log, events), "lab", clock=lambda: datetime(2026, 12, 30, 9)
    )
    return repository, log, events


def _parse(sql: str) -> exp.Expression:
    return sqlglot.parse_one(sql, read="databricks")


# --- construction ------------------------------------------------------------------


def test_the_adapter_is_a_repository_on_the_databricks_dialect(recorded):
    repository, _, _ = recorded

    assert isinstance(repository, Repository)
    assert repository.target.dialect is Dialect.DATABRICKS
    assert repository.catalog == "lab"
    assert repository.target.placeholder == "?"


def test_a_catalog_is_required():
    with pytest.raises(ValueError, match="catalog"):
        UnityCatalogRepository(lambda: None, "  ")


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("https://adb-123.4.azuredatabricks.net/", "adb-123.4.azuredatabricks.net"),
        ("http://host.example", "host.example"),
        ("  host.example  ", "host.example"),
    ],
)
def test_the_host_may_be_given_as_a_url(given, expected):
    assert server_hostname(given) == expected


def test_from_env_names_what_is_missing():
    env = {k: v for k, v in WAREHOUSE_ENV.items() if k not in (TOKEN_VARIABLE, CATALOG_VARIABLE)}

    with pytest.raises(ValueError, match=f"{TOKEN_VARIABLE}, {CATALOG_VARIABLE}"):
        UnityCatalogRepository.from_env(env)


def test_from_env_builds_the_repository_without_connecting():
    repository = UnityCatalogRepository.from_env(WAREHOUSE_ENV)

    assert repository.catalog == "lab"
    assert repository.target.dialect is Dialect.DATABRICKS


def test_configured_needs_host_path_and_token():
    assert configured(WAREHOUSE_ENV)
    assert not configured({k: v for k, v in WAREHOUSE_ENV.items() if k != HTTP_PATH_VARIABLE})
    assert not configured({})


# --- choosing the adapter ----------------------------------------------------------------


def test_open_repository_picks_unity_catalog_on_databricks():
    repository = open_repository(env=WAREHOUSE_ENV)

    assert isinstance(repository, UnityCatalogRepository)
    assert repository.catalog == "lab"


def test_open_repository_takes_the_catalog_from_config_when_the_variable_is_unset():
    env = {k: v for k, v in WAREHOUSE_ENV.items() if k != CATALOG_VARIABLE}

    repository = open_repository({"database": {"catalog": "from_config"}}, env)

    assert isinstance(repository, UnityCatalogRepository)
    assert repository.catalog == "from_config"


def test_open_repository_returns_none_without_a_warehouse_or_a_catalog():
    assert open_repository(env={"DEPLOYMENT_MODE": "databricks", "DATABASE_URL": "x"}) is None
    no_catalog = {k: v for k, v in WAREHOUSE_ENV.items() if k != CATALOG_VARIABLE}
    assert open_repository(env=no_catalog) is None


def test_a_database_url_alone_still_means_postgres():
    repository = open_repository(env={"DATABASE_URL": "postgresql://u:p@h/db"})

    assert type(repository).__name__ == "PostgresRepository"


# --- the SQL it sends -----------------------------------------------------------------------


def test_schema_setup_sends_delta_tables_qualified_with_the_catalog(recorded):
    repository, log, events = recorded

    repository.apply_schema()

    statements = [sql for sql, _ in log]
    creates = [sql for sql in statements if sql.startswith("CREATE TABLE")]
    assert len(creates) == len(repository.manifest.tables)
    assert all("USING DELTA" in sql for sql in creates)
    assert all(f"`lab`.`{repository.manifest.schema}`." in sql for sql in creates)
    assert statements[0] == f"CREATE SCHEMA IF NOT EXISTS `lab`.`{repository.manifest.schema}`"
    assert events == ["commit", "close"]


def test_the_artifact_volume_is_created_in_the_platform_schema(recorded):
    repository, log, events = recorded

    path = repository.create_volume()

    schema = repository.manifest.schema
    assert log == [(f"CREATE VOLUME IF NOT EXISTS `lab`.`{schema}`.`artifacts`", ())]
    assert path == repository.volume_path() == f"/Volumes/lab/{schema}/artifacts"
    assert events == ["commit", "close"]


def test_a_volume_name_that_is_not_an_identifier_is_refused(recorded):
    repository, log, _ = recorded

    with pytest.raises(ValueError, match="not a volume name"):
        repository.create_volume("artifacts`; DROP SCHEMA x")
    assert log == []


def test_recreate_drops_the_schema_first(recorded):
    repository, log, _ = recorded

    repository.apply_schema(recreate=True)

    assert log[0][0] == f"DROP SCHEMA IF EXISTS `lab`.`{repository.manifest.schema}` CASCADE"


def test_every_statement_parses_in_the_databricks_dialect(recorded, student_use_case):
    repository, log, _ = recorded
    repository.apply_schema()
    repository.save_use_case(UseCaseIntake.model_validate(student_use_case))
    repository.list_use_cases()
    repository.list_quarantine("UC-STU-001")
    repository.list_reference("units")

    for sql, _ in log:
        tree = _parse(sql)
        assert not isinstance(tree, exp.Command), sql


def test_parameters_use_positional_markers_and_match_in_number(recorded, student_use_case):
    repository, log, _ = recorded

    repository.save_use_case(UseCaseIntake.model_validate(student_use_case))

    sent = [(sql, params) for sql, params in log if params]
    assert sent, "save_use_case sends parameters"
    for sql, params in sent:
        assert "%s" not in sql
        assert sql.count("?") == len(params), sql


def test_a_failed_statement_rolls_back_and_closes(recorded):
    repository, _, events = recorded

    class FailingCursor(RecordingCursor):
        def execute(self, sql, params=()):
            raise RuntimeError("warehouse is stopped")

    class Failing(RecordingConnection):
        def cursor(self):
            return FailingCursor([])

    repository._connect = lambda: Failing([], events)

    with pytest.raises(RuntimeError, match="warehouse is stopped"):
        repository.list_use_cases()
    assert events == ["rollback", "close"]


# --- the two connections -------------------------------------------------------------------------


def test_spark_connection_passes_positional_parameters_to_spark_sql():
    calls: list[tuple[str, list | None]] = []

    class Row(tuple):
        pass

    class Frame:
        def collect(self):
            return [Row(("UC-1", "Retention"))]

    class FakeSpark:
        def sql(self, sql, args=None):
            calls.append((sql, args))
            return Frame()

    connection = spark_connection(FakeSpark())()
    cursor = connection.cursor()
    cursor.execute("SELECT 1")
    cursor.execute("SELECT `a` FROM `t` WHERE `id` = ?", ("UC-1",))

    assert calls == [("SELECT 1", None), ("SELECT `a` FROM `t` WHERE `id` = ?", ["UC-1"])]
    assert cursor.fetchall() == [("UC-1", "Retention")]
    connection.commit()
    connection.rollback()
    connection.close()  # none of these raise: Spark has no transactions


def test_warehouse_connection_opens_nothing_until_called():
    connect = warehouse_connection("https://host.example/", "/sql/1.0/warehouses/x", "token")

    assert callable(connect)
