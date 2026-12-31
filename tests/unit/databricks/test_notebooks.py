"""The notebooks hold widgets, calls into the package and output, and no SQL.

A notebook cannot be imported or run in CI, so these checks read its source.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

NOTEBOOKS = sorted((Path(__file__).resolve().parents[3] / "databricks" / "notebooks").glob("*.py"))


@pytest.mark.parametrize("notebook", NOTEBOOKS, ids=lambda path: path.name)
def test_a_notebook_reaches_storage_only_through_the_repository(notebook):
    source = notebook.read_text(encoding="utf-8")

    assert "spark.sql(" not in source


@pytest.mark.parametrize("notebook", NOTEBOOKS, ids=lambda path: path.name)
def test_a_notebook_escapes_whatever_it_shows_as_html(notebook):
    source = notebook.read_text(encoding="utf-8")

    for argument in re.findall(r"displayHTML\((.*)\)", source):
        assert "read_text" not in argument, "escape file text with html.escape first"
    if "displayHTML(" in source:
        assert "html.escape(" in source


def test_there_are_notebooks_to_check():
    assert [path.name for path in NOTEBOOKS] == [
        "01_Setup_Schema.py",
        "02_Load_Demo.py",
        "03_Run_Pipeline.py",
    ]
