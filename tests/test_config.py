"""Configuration files load and carry the keys the application reads.

The previous version returned booleans, which pytest counts as a pass, and
opened files relative to the working directory.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

CONFIG_DIR = Path(__file__).resolve().parent.parent / "docker" / "config"


def _load(name: str) -> dict:
    return yaml.safe_load((CONFIG_DIR / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "name",
    ["config.yaml", "config.dev.yaml", "config.prod.yaml", "config.standalone.yaml"],
)
def test_config_file_loads(name):
    assert isinstance(_load(name), dict)


def test_base_config_has_required_sections():
    config = _load("config.yaml")

    assert "type" in config["platform"]
    assert {"catalog", "schemas"} <= set(config["database"])
    assert {"name", "page_title"} <= set(config["application"])


def test_dev_catalog_differs_from_base():
    base = _load("config.yaml")["database"]["catalog"]
    dev = _load("config.dev.yaml")["database"]["catalog"]

    assert dev != base
