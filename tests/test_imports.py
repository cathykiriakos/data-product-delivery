"""Every application module imports, or the test fails.

The previous version of this file returned False on a failed import, which
pytest counts as a pass. A module whose third-party dependency is not installed
is skipped with the dependency named, so a skip is never mistaken for a pass.
"""

from __future__ import annotations

import importlib

import pytest

# module name -> third-party packages it needs at import time
MODULES = {
    "agent_orchestration": ["yaml"],
    "artifact_formatter": [],
    "feedback_loop": [],
    "multi_agent_delivery": ["yaml"],
    "agent_knowledge_graph": [],
    "graph_query_layer": [],
    "schema_setup": ["yaml"],
    "csv_bulk_loader": ["yaml", "pandas"],
    "streamlit_app": ["streamlit", "pandas", "yaml"],
    "streamlit_artifact_viewer": ["streamlit"],
}


@pytest.mark.parametrize("module_name", sorted(MODULES))
def test_module_imports(module_name):
    for dependency in MODULES[module_name]:
        pytest.importorskip(dependency)

    importlib.import_module(module_name)


def test_missing_module_is_an_error():
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("module_that_does_not_exist")
