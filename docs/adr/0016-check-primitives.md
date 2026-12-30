# ADR 0016: Policy checks are primitives plus configuration

Date: 2026-12-30
Status: Accepted

## Context

Before this change every check in the promotion policy was a Python function in `delivery/governance/evaluate.py`, and `policy.yaml` held only its severity and wording. A legal or finance pack (plan of 2026-12-30, slices D6 and D7) would have needed a Python function per check, written by someone who can edit the package, for rules that are mostly "this field is answered" or "this date has not passed". Key decision KD5 in that plan says a pack should declare most checks without Python.

## Decision

1. **Eight check kinds.** `delivery/governance/checks/primitives.py` holds `fact_answered`, `fact_answered_with_basis`, `date_not_passed`, `person_named`, `named_individual_not_group`, `column_decisions_complete`, `columns_consistent_with_fact` and `list_nonempty`. Each is a Pydantic model: a kind, the field path it reads, an optional `when` condition on one other field, and the wording of each issue it can raise as a `str.format` template. The policy file supplies all of it; the code supplies the comparison.
2. **A rule without a `check` block is a Python check.** `delivery/governance/checks/python.py` registers them by id. Five remain: the human subjects question (whether the data is about people is read from two places), the IRB determination (which fields a decision needs depends on the decision), primary keys, foreign keys (both read loosely typed rows with no contract fields) and source files (two fields per file, one issue per file). Each says in its docstring why it is Python.
3. **Everything fails at load.** `compile_checks` runs when the policy is loaded. An unknown kind, an unknown key in a block, a field path the intake contract does not have, a `when` with no comparison, a rule id with neither a block nor a Python check, and a duplicate id each raise `CheckError` with the rule named. Paths are validated by walking the contract's own field annotations, so the contract stays the single definition of what an intake holds.
4. **Wording moves to the pack.** Twelve of the seventeen education checks now carry their issue text in `policy.yaml`. The policy version rose from 4 to 5. Every issue string is byte-identical to what the Python produced, and `tests/unit/governance/test_policy.py` did not change except for the one test that compared the policy to a Python table.
5. **The gap report is unchanged.** Its contract and the demo golden files are untouched.

## Consequences

- A new pack writes checks in YAML and reaches for Python only for the shapes above. A new primitive is a decision: add it when two packs need it, not for one rule.
- Templates can reach into the intake (`{intake.governance.requestor.name}`), which is convenient and also means a template error is a run-time `KeyError` or `AttributeError`. The shipped templates are exercised by the policy tests. A pack author should run `evaluate` on a test intake after editing wording.
- D3 (risk profiles) can override a check's severity by id without knowing whether it is a primitive or Python, because `compile_checks` returns the same callable type for both.
