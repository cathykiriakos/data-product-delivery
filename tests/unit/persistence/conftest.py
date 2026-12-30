"""Repositories for the persistence tests.

The contract tests run against three implementations of the port:

- ``memory``: the in-memory repository.
- ``sqlite``: the real ``SqlRepository`` SQL, executed by SQLite through a thin
  shim. It is not a supported backend. It is here so the SQL the PostgreSQL
  adapter sends is exercised on every machine, including ones with no database.
- ``postgres``: the PostgreSQL adapter on a real database. It runs when
  ``DELIVERY_TEST_DATABASE_URL`` is set, which CI does.
"""

from __future__ import annotations

import itertools
import os
import sqlite3
from datetime import date, datetime, timedelta

import pytest

from delivery.artifacts.dialect import Dialect, Target
from delivery.persistence import InMemoryRepository
from delivery.persistence.sql import SqlRepository

sqlite3.register_adapter(date, lambda value: value.isoformat())
sqlite3.register_adapter(datetime, lambda value: value.isoformat(sep=" "))
sqlite3.register_converter("DATE", lambda raw: date.fromisoformat(raw.decode()))
sqlite3.register_converter("TIMESTAMP", lambda raw: datetime.fromisoformat(raw.decode()))
sqlite3.register_converter("BOOLEAN", lambda raw: bool(int(raw)))


class _Cursor:
    """Translate the few things SQLite spells differently from PostgreSQL."""

    def __init__(self, connection: sqlite3.Connection):
        self._connection = connection
        self._cursor = connection.cursor()

    def execute(self, sql: str, params: tuple = ()):
        statement = sql.strip()
        if statement.startswith("CREATE SCHEMA"):
            return  # the schema is an attached database, created with the connection
        if statement.startswith("DROP SCHEMA"):
            tables = self._connection.execute(
                "SELECT name FROM delivery.sqlite_master WHERE type = 'table'"
            ).fetchall()
            for (name,) in tables:
                self._connection.execute(f'DROP TABLE delivery."{name}"')
            return
        self._cursor.execute(sql.replace("%s", "?"), params)

    def fetchall(self):
        return self._cursor.fetchall()

    def close(self):
        self._cursor.close()


class _Connection:
    """One shared SQLite connection that survives the repository's close calls."""

    def __init__(self):
        self._connection = sqlite3.connect(":memory:", detect_types=sqlite3.PARSE_DECLTYPES)
        self._connection.execute("ATTACH DATABASE ':memory:' AS delivery")

    def cursor(self):
        return _Cursor(self._connection)

    def commit(self):
        self._connection.commit()

    def rollback(self):
        self._connection.rollback()

    def close(self):
        pass

    def raw(self) -> sqlite3.Connection:
        return self._connection


class SqliteRepository(SqlRepository):
    def __init__(self, clock):
        super().__init__(Target(Dialect.POSTGRES), clock)
        self.connection = _Connection()

    def connect(self):
        return self.connection


def ticking_clock():
    """A clock that starts at a fixed instant and advances one second per call."""
    ticks = itertools.count()
    start = datetime(2026, 12, 14, 9, 0, 0)
    return lambda: start + timedelta(seconds=next(ticks))


@pytest.fixture(
    params=[
        "memory",
        "sqlite",
        pytest.param("postgres", marks=pytest.mark.postgres),
        pytest.param("databricks", marks=pytest.mark.databricks),
    ]
)
def repository(request):
    clock = ticking_clock()
    if request.param == "memory":
        repo = InMemoryRepository(clock)
    elif request.param == "sqlite":
        repo = SqliteRepository(clock)
    elif request.param == "postgres":
        url = os.environ.get("DELIVERY_TEST_DATABASE_URL")
        if not url:
            pytest.skip("DELIVERY_TEST_DATABASE_URL is not set")
        pytest.importorskip("psycopg2")
        from delivery.persistence.postgres import PostgresRepository

        repo = PostgresRepository(url, clock)
    else:
        # Live, against a SQL warehouse. The schema in this catalog is dropped
        # and recreated, so name a scratch catalog.
        catalog = os.environ.get("DELIVERY_TEST_CATALOG")
        if not catalog:
            pytest.skip("DELIVERY_TEST_CATALOG is not set")
        pytest.importorskip("databricks.sql")
        from delivery.persistence import unity_catalog

        repo = unity_catalog.UnityCatalogRepository.from_env(
            {**os.environ, unity_catalog.CATALOG_VARIABLE: catalog}, clock
        )
    repo.apply_schema(recreate=True)
    return repo


@pytest.fixture
def sqlite_repository():
    repo = SqliteRepository(ticking_clock())
    repo.apply_schema()
    return repo
