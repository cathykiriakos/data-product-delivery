"""Data quality assertions and the lineage graph."""

from __future__ import annotations

import json
import sqlite3

import pytest
from agent_knowledge_graph import AgentKnowledgeGraph

from delivery.artifacts import assertions as dq
from delivery.artifacts import lineage
from delivery.artifacts.dialect import Dialect, Target
from delivery.artifacts.validate import check_assertions_parse, check_lineage
from delivery.pipeline import run_pipeline

POSTGRES = Target(Dialect.POSTGRES)
DATABRICKS = Target(Dialect.DATABRICKS, "lab")


@pytest.fixture(autouse=True)
def _in_tmp(in_tmp_cwd):
    """Artifacts are written relative to the working directory."""


def _outputs(use_case: dict) -> dict:
    result = run_pipeline(use_case["use_case_id"], use_case, platform="postgresql")
    return result.state.agent_outputs


def _assertions(use_case: dict, target: Target = POSTGRES) -> list[dq.Assertion]:
    outputs = _outputs(use_case)
    return dq.build_assertions(
        target, outputs["quality_engineering"], outputs["data_architect"], outputs["data_modeling"]
    )


# --- assertions ------------------------------------------------------------------


def test_not_null_rule_becomes_a_select_of_null_rows(student_use_case):
    assertion = _assertions(student_use_case)[0]

    assert assertion.status == dq.GENERATED
    assert assertion.name == "student_id_present"
    assert assertion.table == "gold.dim_students"
    assert assertion.sql == 'SELECT * FROM "gold"."dim_students" WHERE "student_id" IS NULL'


def test_unique_rule_becomes_a_select_of_duplicates(student_use_case):
    assertion = _assertions(student_use_case)[1]

    assert assertion.sql == (
        'SELECT "enrollment_id", COUNT(*) AS occurrences FROM "gold"."fact_enrollments" '
        'GROUP BY "enrollment_id" HAVING COUNT(*) > 1'
    )


def test_rule_type_without_a_generated_form_is_listed_with_a_reason(student_use_case):
    assertion = _assertions(student_use_case)[2]

    assert assertion.status == dq.NOT_GENERATED
    assert assertion.sql == ""
    assert "RANGE_CHECK" in assertion.reason
    assert assertion.source_sql == "SELECT * FROM students WHERE cumulative_gpa > 4"


def test_rule_on_a_column_the_schema_lacks_is_not_generated(student_use_case):
    student_use_case["data_quality_rules"] = [
        {
            "rule_name": "Advisor present",
            "rule_type_code": "NOT_NULL",
            "target_table": "students",
            "target_column": "advisor_id",
        }
    ]

    (assertion,) = _assertions(student_use_case)

    assert assertion.status == dq.NOT_GENERATED
    assert "'advisor_id'" in assertion.reason and "not in the generated schema" in assertion.reason


def test_rule_without_a_table_is_not_generated(student_use_case):
    student_use_case["data_quality_rules"] = [{"rule_name": "Loose", "rule_type_code": "UNIQUE"}]

    (assertion,) = _assertions(student_use_case)

    assert assertion.reason == "The rule names no target table or column."


def test_no_rules_means_no_assertions(minimal_use_case):
    assert _assertions(minimal_use_case) == []


def test_every_rule_is_accounted_for(full_use_case):
    assertions = _assertions(full_use_case)

    assert len(assertions) == len(full_use_case["data_quality_rules"])
    assert all(a.sql or a.reason for a in assertions)
    assert sum(a.status == dq.GENERATED for a in assertions) == 2


def test_rules_with_the_same_name_get_distinct_assertion_names(student_use_case):
    rule = student_use_case["data_quality_rules"][0]
    student_use_case["data_quality_rules"] = [rule, dict(rule)]

    names = [a.name for a in _assertions(student_use_case)]

    assert len(set(names)) == 2


@pytest.mark.parametrize("target", [POSTGRES, DATABRICKS], ids=["postgres", "databricks"])
def test_generated_assertions_parse_in_each_dialect(student_use_case, target):
    check = check_assertions_parse(_assertions(student_use_case, target), target)

    assert check.passed, check.detail
    assert check.detail.startswith("2 of 3 rules")


def test_script_holds_only_generated_assertions(student_use_case):
    assertions = _assertions(student_use_case)

    script = dq.render_script(POSTGRES, "UC-STU-001", assertions)

    assert script.count("-- assertion:") == 2
    assert "cumulative_gpa > 4" not in script
    assert "2 of 3 rules have a generated assertion" in script


def test_assertions_return_failing_rows_on_bad_data_and_none_on_clean():
    # SQLite stands in for a database here: the two generated forms are plain
    # SQL. The PostgreSQL integration test runs the same assertions for real.
    target = Target(Dialect.POSTGRES)
    connection = sqlite3.connect(":memory:")
    connection.execute("ATTACH DATABASE ':memory:' AS gold")
    connection.execute('CREATE TABLE gold.dim_students ("student_id" TEXT)')
    connection.execute('CREATE TABLE gold.fact_enrollments ("enrollment_id" TEXT)')
    quality = {
        "dq_rules": [
            {
                "rule_name": "id present",
                "rule_type": "NOT_NULL",
                "rule_sql": "",
                "severity": "CRITICAL",
                "target_table": "students",
                "target_column": "student_id",
            },
            {
                "rule_name": "id unique",
                "rule_type": "UNIQUE",
                "rule_sql": "",
                "severity": "CRITICAL",
                "target_table": "enrollments",
                "target_column": "enrollment_id",
            },
        ]
    }
    column = {"name": "student_id"}
    modeling = {
        "dimensions": [{"table_name": "dim_students", "columns": [column]}],
        "facts": [{"table_name": "fact_enrollments", "columns": [{"name": "enrollment_id"}]}],
    }
    assertions = dq.build_assertions(target, quality, {"silver_tables": []}, modeling)

    connection.execute("INSERT INTO gold.dim_students VALUES ('S1')")
    connection.execute("INSERT INTO gold.fact_enrollments VALUES ('E1')")
    assert dq.run_assertions(connection, assertions) == {"id_present": 0, "id_unique": 0}

    connection.execute("INSERT INTO gold.dim_students VALUES (NULL)")
    connection.execute("INSERT INTO gold.fact_enrollments VALUES ('E1')")
    assert dq.run_assertions(connection, assertions) == {"id_present": 1, "id_unique": 1}


# --- lineage -----------------------------------------------------------------------


def _graph(use_case: dict) -> lineage.LineageGraph:
    engineering = _outputs(use_case)["senior_data_engineering"]
    return lineage.build_graph(use_case["use_case_id"], engineering)


def test_graph_has_one_node_per_table_and_no_repeated_edges(student_use_case):
    graph = _graph(student_use_case)

    assert len(graph.nodes) == len(set(graph.nodes))
    assert len(graph.edges) == len(set(graph.edges))
    assert ("source.students", "bronze.students_raw") in graph.edges
    assert ("bronze.students_raw", "silver.students_cleaned") in graph.edges
    assert ("silver.students_cleaned", "gold.dim_students") in graph.edges


def test_graph_json_and_diagram_describe_the_same_graph(student_use_case):
    graph = _graph(student_use_case)

    from_json = lineage.parse_graph_json(lineage.to_graph_json(graph))
    from_diagram = lineage.parse_mermaid(lineage.to_mermaid(graph))

    assert from_json == from_diagram == (set(graph.nodes), graph.edge_set())
    assert check_lineage(graph, lineage.to_graph_json(graph), lineage.to_mermaid(graph)).passed


def test_lineage_check_fails_when_the_diagram_drops_an_edge(student_use_case):
    graph = _graph(student_use_case)
    diagram = "\n".join(lineage.to_mermaid(graph).splitlines()[:-1])

    check = check_lineage(graph, lineage.to_graph_json(graph), diagram)

    assert not check.passed
    assert "diagram" in check.detail


def test_lineage_check_fails_when_graph_json_drops_a_node(student_use_case):
    graph = _graph(student_use_case)
    document = json.loads(lineage.to_graph_json(graph))
    document["nodes"].pop()

    check = check_lineage(graph, json.dumps(document), lineage.to_mermaid(graph))

    assert not check.passed
    assert "graph.json" in check.detail


def test_graph_explorer_can_load_graph_json(student_use_case):
    graph = _graph(student_use_case)

    loaded = AgentKnowledgeGraph.from_json(lineage.to_graph_json(graph))

    assert len(loaded.nodes) == len(graph.nodes)
    assert len(loaded.edges) == len(graph.edges)


def test_graph_json_is_typed_by_layer(student_use_case):
    document = json.loads(lineage.to_graph_json(_graph(student_use_case)))
    by_id = {node["node_id"]: node for node in document["nodes"]}

    assert by_id["source.students"]["node_type"] == "SOURCE_TABLE"
    assert by_id["gold.dim_students"]["node_type"] == "TARGET_TABLE"
    assert by_id["gold.dim_students"]["attributes"] == {"layer": "gold"}
    assert document["edges"][0]["edge_id"] == "E-0001"


def test_empty_intake_gives_an_empty_graph():
    graph = lineage.build_graph("UC-0", {"lineage_chains": []})

    assert graph.nodes == () and graph.edges == ()
    assert lineage.parse_mermaid(lineage.to_mermaid(graph)) == (set(), set())
