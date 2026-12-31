"""Domain packs: finding them, validating them, and the floors no pack may loosen."""

from __future__ import annotations

import copy
import tomllib
from fnmatch import fnmatch
from pathlib import Path

import pytest

from delivery import domains
from delivery.domains import (
    DEFAULT_PACK,
    PACK_VARIABLE,
    PackError,
    available_packs,
    load_pack,
    parse_pack,
    read_pack_yaml,
)
from delivery.governance import classification, evaluate
from delivery.governance.classification import (
    MaskStrategy,
    Sensitivity,
    load_sensitivity_types,
    parse_sensitivity_types,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
DOMAINS_DIR = REPO_ROOT / "delivery" / "domains"


@pytest.fixture
def education_types() -> dict:
    """The education types as plain data, with the shared types spliced in."""
    return copy.deepcopy(classification.expanded_types("education"))


@pytest.fixture
def education_pack() -> dict:
    return copy.deepcopy(read_pack_yaml("pack.yaml", "education"))


def _type(data: dict, code: str) -> dict:
    return next(entry for entry in data["types"] if entry["code"] == code)


# --- finding packs -----------------------------------------------------------------


def test_education_is_shipped_and_is_the_default(monkeypatch):
    monkeypatch.delenv(PACK_VARIABLE, raising=False)

    assert "education" in available_packs()
    assert DEFAULT_PACK == "education"
    assert domains.active_pack_id() == "education"
    assert load_pack().label == "Education"


def test_the_environment_names_the_active_pack(monkeypatch):
    monkeypatch.setenv(PACK_VARIABLE, "  education ")

    assert domains.active_pack_id() == "education"


def test_an_unknown_pack_fails_and_lists_the_ones_available(monkeypatch):
    monkeypatch.setenv(PACK_VARIABLE, "astrology")

    with pytest.raises(PackError, match="astrology.*Available: .*education"):
        load_pack()


def test_a_missing_file_in_a_pack_is_named():
    with pytest.raises(PackError, match="education.*no trees.yaml"):
        read_pack_yaml("trees.yaml", "education")


def test_the_loaded_types_and_disclaimer_come_from_the_active_pack():
    assert load_sensitivity_types("education") == classification.sensitivity_types()
    assert classification.disclaimer() == load_pack("education").disclaimer


def test_the_policy_comes_from_the_active_pack(monkeypatch):
    monkeypatch.delenv(evaluate.POLICY_FILE_VARIABLE, raising=False)

    from delivery.governance import policy

    assert policy._policy_of.__wrapped__("education") == read_pack_yaml("policy.yaml", "education")


def test_each_fact_has_one_home():
    """The policy moved into the pack. A second copy would drift."""
    assert not (REPO_ROOT / "delivery" / "governance" / "policy.yaml").exists()


def test_every_pack_file_ships_in_the_wheel():
    config = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    patterns = config["tool"]["setuptools"]["package-data"]["delivery"]
    for pack_id in available_packs():
        for path in (DOMAINS_DIR / pack_id).rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                relative = path.relative_to(REPO_ROOT / "delivery").as_posix()
                assert any(fnmatch(relative, pattern) for pattern in patterns), relative


# --- pack.yaml -------------------------------------------------------------------


def test_an_unknown_key_in_pack_yaml_is_named(education_pack):
    education_pack["regulator"] = "anyone"

    with pytest.raises(PackError, match="regulator"):
        parse_pack(education_pack, "education")


def test_pack_yaml_must_name_its_own_folder(education_pack):
    with pytest.raises(PackError, match="says its id is 'education'"):
        parse_pack(education_pack, "legal")


@pytest.mark.parametrize("phrase", domains.DISCLAIMER_MUST_SAY)
def test_a_disclaimer_that_stops_denying_a_clearance_fails(education_pack, phrase):
    education_pack["disclaimer"] = education_pack["disclaimer"].replace(phrase, "something")

    with pytest.raises(PackError, match=phrase):
        parse_pack(education_pack, "education")


# --- sensitivity.yaml and the floors ---------------------------------------------


def test_an_unknown_key_in_a_type_is_named(education_types):
    _type(education_types, "EMAIL")["severity"] = "high"

    with pytest.raises(PackError, match="severity"):
        parse_sensitivity_types(education_types, "test")


def test_an_unknown_strategy_is_rejected(education_types):
    _type(education_types, "EMAIL")["strategy"] = "ENCRYPT"

    with pytest.raises(PackError, match="strategy"):
        parse_sensitivity_types(education_types, "test")


@pytest.mark.parametrize("strategy", ["HASH", "LAST4", "REDACT", "YEAR_ONLY"])
def test_a_government_identifier_must_default_to_remove(education_types, strategy):
    _type(education_types, "GOVERNMENT_ID")["strategy"] = strategy

    with pytest.raises(PackError, match="GOVERNMENT_ID must be RESTRICTED with strategy REMOVE"):
        parse_sensitivity_types(education_types, "test")


def test_a_government_identifier_must_be_restricted(education_types):
    _type(education_types, "GOVERNMENT_ID")["sensitivity"] = "CONFIDENTIAL"

    with pytest.raises(PackError, match="GOVERNMENT_ID"):
        parse_sensitivity_types(education_types, "test")


def test_every_pack_defines_a_government_identifier(education_types):
    education_types["types"] = [
        entry for entry in education_types["types"] if entry["code"] != "GOVERNMENT_ID"
    ]

    with pytest.raises(PackError, match="must define GOVERNMENT_ID"):
        parse_sensitivity_types(education_types, "test")


def test_keep_cannot_be_a_default(education_types):
    _type(education_types, "EMAIL")["strategy"] = "KEEP"

    with pytest.raises(PackError, match="KEEP.*EMAIL"):
        parse_sensitivity_types(education_types, "test")


def test_a_code_listed_twice_is_rejected(education_types):
    education_types["types"].append(copy.deepcopy(_type(education_types, "EMAIL")))

    with pytest.raises(PackError, match="listed twice: EMAIL"):
        parse_sensitivity_types(education_types, "test")


def test_owner_marked_is_reserved(education_types):
    _type(education_types, "EMAIL")["code"] = "OWNER_MARKED"

    with pytest.raises(PackError, match="reserved"):
        parse_sensitivity_types(education_types, "test")


@pytest.mark.parametrize("phrase", ["Student_ID", "student id", "student-id", "_id", ""])
def test_a_phrase_must_be_lower_case_tokens(education_types, phrase):
    _type(education_types, "STUDENT_ID")["phrases"] = [phrase]

    with pytest.raises(PackError, match="phrase"):
        parse_sensitivity_types(education_types, "test")


def test_a_valid_pack_keeps_its_order(education_types):
    education_types["types"].reverse()

    loaded = parse_sensitivity_types(education_types, "test")

    assert [entry.code for entry in loaded] == [
        entry.code for entry in reversed(classification.sensitivity_types())
    ]
    assert loaded[-1].sensitivity is Sensitivity.RESTRICTED
    assert loaded[-1].strategy is MaskStrategy.REMOVE


def test_the_shipped_packs_all_load():
    assert available_packs() == ["education", "finance", "legal"]
    for pack_id in available_packs():
        load_pack(pack_id)
        load_sensitivity_types(pack_id)
        assert "checks" in read_pack_yaml("policy.yaml", pack_id)


# --- the shared core folder and `include: core` (ADR 0020) ----------------------------------------


def test_the_shared_folder_is_not_a_pack():
    assert domains.SHARED_FOLDER not in available_packs()
    assert not (DOMAINS_DIR / domains.SHARED_FOLDER / "pack.yaml").exists()
    with pytest.raises(PackError, match="No domain pack named 'core'"):
        load_pack("core")
    assert "types" in domains.read_shared_yaml("sensitivity.yaml")


def test_the_shared_folder_ships_in_the_wheel():
    config = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    patterns = config["tool"]["setuptools"]["package-data"]["delivery"]
    for path in (DOMAINS_DIR / domains.SHARED_FOLDER).glob("*.yaml"):
        relative = path.relative_to(REPO_ROOT / "delivery").as_posix()
        assert any(fnmatch(relative, pattern) for pattern in patterns), relative


def test_every_pack_includes_the_shared_person_identifiers():
    shared = [spec["code"] for spec in domains.read_shared_yaml("sensitivity.yaml")["types"]]
    assert shared == ["GOVERNMENT_ID", "DATE_OF_BIRTH", "EMAIL", "PHONE", "NAME", "ADDRESS"]
    for pack_id in available_packs():
        raw = read_pack_yaml("sensitivity.yaml", pack_id)["types"]
        assert raw[0].get("include") == "core", pack_id
        codes = [entry.code for entry in load_sensitivity_types(pack_id)]
        assert codes[: len(shared)] == shared, pack_id
        assert len(codes) == len(set(codes)), pack_id


def test_an_include_splices_the_shared_types_in_place_and_adds_phrases():
    data = {
        "types": [
            {
                "code": "OWN",
                "label": "Own",
                "sensitivity": "CONFIDENTIAL",
                "strategy": "REDACT",
                "phrases": ["own_thing"],
            },
            {"include": "core", "add_phrases": {"NAME": ["student_name"]}},
        ]
    }

    loaded = parse_sensitivity_types(data, "test")

    assert [entry.code for entry in loaded][:2] == ["OWN", "GOVERNMENT_ID"]
    name = next(entry for entry in loaded if entry.code == "NAME")
    assert ("student", "name") in name.phrases and ("first", "name") in name.phrases
    assert ("student", "name") not in next(
        entry for entry in load_sensitivity_types("legal") if entry.code == "NAME"
    ).phrases


def test_an_include_may_only_add_phrases_to_a_shared_type():
    with pytest.raises(PackError, match="add_phrases names PLANET, which the shared types"):
        parse_sensitivity_types(
            {"types": [{"include": "core", "add_phrases": {"PLANET": ["mars"]}}]}, "test"
        )
    with pytest.raises(PackError, match="Extra inputs are not permitted"):
        parse_sensitivity_types(
            {"types": [{"include": "core", "strategy": "REMOVE"}]}, "test"
        )
    with pytest.raises(PackError, match="phrase"):
        parse_sensitivity_types(
            {"types": [{"include": "core", "add_phrases": {"NAME": ["Student Name"]}}]}, "test"
        )


def test_a_pack_that_defines_a_shared_code_itself_is_rejected():
    data = classification.expanded_types("education")
    data["types"].insert(0, {"include": "core"})

    with pytest.raises(PackError, match="type codes listed twice"):
        parse_sensitivity_types(data, "test")


def test_switching_the_active_pack_changes_the_types_and_the_disclaimer(activate_pack):
    assert classification.classify_column("work_product_notes") is None

    activate_pack("legal")

    assert classification.classify_column("work_product_notes").code == "PRIVILEGED_CONTENT"
    assert classification.classify_column("term_gpa") is None
    assert classification.classify_column("ssn").code == "GOVERNMENT_ID"  # shared
    assert "privilege" in classification.disclaimer()
