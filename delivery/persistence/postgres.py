"""The PostgreSQL adapter."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

from delivery.artifacts.dialect import Dialect, Target
from delivery.persistence.sql import SqlRepository


class PostgresRepository(SqlRepository):
    """A repository on a PostgreSQL database named by a connection URL."""

    def __init__(self, database_url: str, clock: Callable[[], datetime] = datetime.now):
        super().__init__(Target(Dialect.POSTGRES), clock)
        self._database_url = database_url

    def connect(self) -> Any:
        import psycopg2  # imported here so the package loads without the driver

        return psycopg2.connect(self._database_url)
