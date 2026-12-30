"""Persistence: one port, and the adapters behind it.

``open_repository`` is the only place that decides which adapter to use.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from delivery.persistence.memory import InMemoryRepository
from delivery.persistence.port import (
    ReferenceValue,
    Repository,
    RunSnapshot,
    SchemaVersionMismatch,
    UseCaseNotFound,
    UseCaseSummary,
)
from delivery.platform import Platform, resolve_platform


def open_repository(
    config: Mapping[str, Any] | None = None, env: Mapping[str, str] | None = None
) -> Repository | None:
    """The repository for the active platform, or None when no database is configured.

    On PostgreSQL the database is named by ``DATABASE_URL``. On Databricks the
    SQL warehouse is named by ``DATABRICKS_HOST``, ``DATABRICKS_HTTP_PATH`` and
    ``DATABRICKS_TOKEN``, and the catalog by ``DELIVERY_CATALOG``. A caller that
    gets None runs without storage: the pipeline still works from an intake it
    is handed, and writes its artifacts to disk.
    """
    env = env or {}
    if resolve_platform(config, env) is Platform.POSTGRES:
        database_url = env.get("DATABASE_URL", "").strip()
        if database_url:
            from delivery.persistence.postgres import PostgresRepository

            return PostgresRepository(database_url)
        return None
    from delivery.persistence import unity_catalog

    if unity_catalog.configured(env):
        catalog = env.get(unity_catalog.CATALOG_VARIABLE, "").strip()
        catalog = catalog or str(((config or {}).get("database") or {}).get("catalog") or "")
        if catalog:
            return unity_catalog.UnityCatalogRepository.from_env(
                {**env, unity_catalog.CATALOG_VARIABLE: catalog}
            )
    return None


def stored_use_case(repository: Repository | None, use_case_id: str) -> dict[str, Any] | None:
    """A stored intake as the dictionary the pipeline reads, or None.

    None means there is no repository or no such use case. An entrypoint that
    gets None decides for itself what to run on.
    """
    if repository is None:
        return None
    try:
        return repository.load_use_case(use_case_id).model_dump(mode="json")
    except UseCaseNotFound:
        return None


__all__ = [
    "InMemoryRepository",
    "ReferenceValue",
    "Repository",
    "RunSnapshot",
    "SchemaVersionMismatch",
    "UseCaseNotFound",
    "UseCaseSummary",
    "open_repository",
    "stored_use_case",
]
