"""Load the table manifest."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from importlib import resources

import yaml

from delivery.logical_types import is_logical_type


@dataclass(frozen=True)
class ColumnDef:
    name: str
    type: str
    nullable: bool = True


@dataclass(frozen=True)
class TableDef:
    name: str
    description: str
    primary_key: tuple[str, ...]
    columns: tuple[ColumnDef, ...]

    @property
    def column_names(self) -> tuple[str, ...]:
        return tuple(column.name for column in self.columns)


@dataclass(frozen=True)
class Manifest:
    version: int
    schema: str
    tables: tuple[TableDef, ...]

    def table(self, name: str) -> TableDef:
        return next(table for table in self.tables if table.name == name)


@cache
def load_manifest() -> Manifest:
    """The manifest shipped with the package, checked for internal consistency."""
    text = resources.files("delivery.persistence").joinpath("manifest.yaml").read_text("utf-8")
    raw = yaml.safe_load(text)
    tables = []
    for entry in raw["tables"]:
        columns = tuple(
            ColumnDef(c["name"], c["type"], c.get("nullable", True)) for c in entry["columns"]
        )
        names = [column.name for column in columns]
        for column in columns:
            if not is_logical_type(column.type):
                where = f"{entry['name']}.{column.name}"
                raise ValueError(f"{where}: {column.type!r} is not a logical type")
        if len(names) != len(set(names)):
            raise ValueError(f"{entry['name']}: a column name is repeated")
        missing = [key for key in entry["primary_key"] if key not in names]
        if missing:
            raise ValueError(f"{entry['name']}: primary key names unknown columns {missing}")
        nullable_keys = [c.name for c in columns if c.name in entry["primary_key"] and c.nullable]
        if nullable_keys:
            raise ValueError(f"{entry['name']}: primary key columns {nullable_keys} are nullable")
        tables.append(
            TableDef(
                entry["name"],
                " ".join(entry["description"].split()),
                tuple(entry["primary_key"]),
                columns,
            )
        )
    return Manifest(raw["version"], raw["schema"], tuple(tables))
