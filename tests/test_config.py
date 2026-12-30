"""The configuration file loads and carries the keys the application reads."""

from __future__ import annotations

from pathlib import Path

import yaml

from delivery.persistence.setup import REFERENCE_LISTS

CONFIG_DIR = Path(__file__).resolve().parent.parent / "docker" / "config"


def _load(name: str) -> dict:
    return yaml.safe_load((CONFIG_DIR / name).read_text(encoding="utf-8"))


def test_there_is_one_config_file():
    assert sorted(path.name for path in CONFIG_DIR.glob("*.yaml")) == ["config.yaml"]


def test_config_has_the_sections_the_code_reads():
    config = _load("config.yaml")

    assert config["platform"]["type"] in ("postgres", "databricks")
    assert config["database"]["catalog"]
    assert {"name", "page_title"} <= set(config["application"])
    assert set(REFERENCE_LISTS.values()) <= set(config["reference_data"])


def _keys(node, found=None):
    found = found if found is not None else []
    if isinstance(node, dict):
        for key, value in node.items():
            found.append(str(key).lower())
            _keys(value, found)
    elif isinstance(node, list):
        for value in node:
            _keys(value, found)
    return found


def test_config_holds_no_secret():
    for key in _keys(_load("config.yaml")):
        for word in ("password", "token", "secret", "api_key"):
            assert word not in key, key


def test_env_example_holds_placeholders_only():
    for line in (CONFIG_DIR / ".env.example").read_text(encoding="utf-8").splitlines():
        if line.startswith("DATABRICKS_TOKEN=") or line.startswith("# DATABRICKS_TOKEN="):
            assert line.endswith("="), "the example must not carry a token"
