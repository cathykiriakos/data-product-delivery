"""The Unity Catalog adapter: the shared repository on Databricks.

The same ``SqlRepository`` serves PostgreSQL and Databricks. This module adds
what differs on Databricks: the dialect target with a catalog, and a way to get
a DB-API connection. There are two:

- ``warehouse_connection``: the Databricks SQL connector against a SQL
  warehouse. For the web app, the CLI, the MCP server and anything that runs
  outside the workspace. Needs ``databricks-sql-connector``.
- ``spark_connection``: the ``spark`` session a notebook already has, wrapped
  to look like a DB-API connection. Needs no warehouse and no extra package.

Delta tables have no multi-statement transactions. An upsert in this
repository is a delete and an insert, and on Databricks they are two separate
statements. A failure between them leaves the row missing until the next save.

    repository = UnityCatalogRepository.from_env(os.environ)
    repository = UnityCatalogRepository(spark_connection(spark), catalog="analytics")
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from typing import Any

from delivery.artifacts.dialect import Dialect, Target
from delivery.persistence.sql import SqlRepository

# Environment variables the adapter reads. The first three follow the names the
# Databricks documentation uses for the SQL connector.
HOST_VARIABLE = "DATABRICKS_HOST"
HTTP_PATH_VARIABLE = "DATABRICKS_HTTP_PATH"
TOKEN_VARIABLE = "DATABRICKS_TOKEN"
CATALOG_VARIABLE = "DELIVERY_CATALOG"

Connect = Callable[[], Any]


def configured(env: Mapping[str, str]) -> bool:
    """True when the environment names a SQL warehouse to connect to."""
    needed = (HOST_VARIABLE, HTTP_PATH_VARIABLE, TOKEN_VARIABLE)
    return all(env.get(name, "").strip() for name in needed)


def server_hostname(host: str) -> str:
    """``DATABRICKS_HOST`` may be a URL. The connector wants the bare host name."""
    host = host.strip()
    for prefix in ("https://", "http://"):
        if host.lower().startswith(prefix):
            host = host[len(prefix) :]
    return host.rstrip("/")


def warehouse_connection(host: str, http_path: str, token: str) -> Connect:
    """A connect function for the Databricks SQL connector.

    The connector is imported when the connection is opened, so the package
    loads without it, and the import error names the package to install.
    """

    def connect() -> Any:
        try:
            from databricks import sql as databricks_sql
        except ImportError as error:  # pragma: no cover - depends on the environment
            raise ImportError(
                "The Unity Catalog adapter needs the databricks-sql-connector package."
            ) from error
        return databricks_sql.connect(
            server_hostname=server_hostname(host), http_path=http_path, access_token=token
        )

    return connect


class _SparkCursor:
    """The part of a DB-API cursor the repository uses, over ``spark.sql``.

    Parameters go to Spark as positional ``?`` markers (Spark 3.5 and later,
    Databricks Runtime 14 and later).
    """

    def __init__(self, spark: Any):
        self._spark = spark
        self._rows: list[tuple] = []

    def execute(self, sql: str, params: Sequence[Any] = ()) -> None:
        frame = self._spark.sql(sql, args=list(params)) if params else self._spark.sql(sql)
        self._rows = [tuple(row) for row in frame.collect()]

    def fetchall(self) -> list[tuple]:
        return self._rows

    def close(self) -> None:
        self._rows = []


class _SparkConnection:
    """A DB-API shaped wrapper around a Spark session. Commit and rollback do nothing."""

    def __init__(self, spark: Any):
        self._spark = spark

    def cursor(self) -> _SparkCursor:
        return _SparkCursor(self._spark)

    def commit(self) -> None:
        return None

    def rollback(self) -> None:
        return None

    def close(self) -> None:
        return None


def spark_connection(spark: Any) -> Connect:
    """A connect function over the Spark session a notebook already has."""
    return lambda: _SparkConnection(spark)


# The volume the notebooks write pipeline artifacts to.
ARTIFACT_VOLUME = "artifacts"
_VOLUME_NAME = re.compile(r"^[a-z][a-z0-9_]*$")


class UnityCatalogRepository(SqlRepository):
    """The repository on Unity Catalog, in the schema the manifest names, in one catalog."""

    def __init__(
        self, connect: Connect, catalog: str, clock: Callable[[], datetime] = datetime.now
    ):
        if not catalog.strip():
            raise ValueError("a Unity Catalog repository needs a catalog name")
        super().__init__(Target(Dialect.DATABRICKS, catalog.strip()), clock)
        self._connect = connect

    @classmethod
    def from_env(
        cls, env: Mapping[str, str], clock: Callable[[], datetime] = datetime.now
    ) -> UnityCatalogRepository:
        """The repository on the SQL warehouse the environment names.

        Raises ``ValueError`` naming the variable that is missing.
        """
        missing = [
            name
            for name in (HOST_VARIABLE, HTTP_PATH_VARIABLE, TOKEN_VARIABLE, CATALOG_VARIABLE)
            if not env.get(name, "").strip()
        ]
        if missing:
            raise ValueError(f"set {', '.join(missing)} to use Unity Catalog")
        connect = warehouse_connection(
            env[HOST_VARIABLE], env[HTTP_PATH_VARIABLE].strip(), env[TOKEN_VARIABLE].strip()
        )
        return cls(connect, env[CATALOG_VARIABLE], clock)

    @property
    def catalog(self) -> str:
        return self.target.catalog or ""

    def volume_path(self, name: str = ARTIFACT_VOLUME) -> str:
        """Where a volume of the platform schema is mounted, as a file path."""
        return f"/Volumes/{self.catalog}/{self.manifest.schema}/{name}"

    def create_volume(self, name: str = ARTIFACT_VOLUME) -> str:
        """Create a volume in the platform schema if it is missing, and return its path.

        Artifacts are written there. Like ``apply_schema``, this never drops anything.
        """
        if not _VOLUME_NAME.match(name):
            raise ValueError(f"{name!r} is not a volume name")
        with self._transaction() as cursor:
            cursor.execute(
                f"CREATE VOLUME IF NOT EXISTS {self.target.table(self.manifest.schema, name)}"
            )
        return self.volume_path(name)

    def connect(self) -> Any:
        return self._connect()


__all__ = [
    "ARTIFACT_VOLUME",
    "CATALOG_VARIABLE",
    "HOST_VARIABLE",
    "HTTP_PATH_VARIABLE",
    "TOKEN_VARIABLE",
    "UnityCatalogRepository",
    "configured",
    "server_hostname",
    "spark_connection",
    "warehouse_connection",
]
