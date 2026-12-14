import pytest
from scripts.automerge_decide import decide

OK = ["docs/plans/x.md", "README.md"]


def test_plain_ready_pr_is_merged_automatically():
    assert decide(OK, [], draft=False) == (True, "eligible")


def test_draft_is_never_auto_merged():
    assert decide(OK, [], draft=True)[0] is False


def test_keep_label_blocks():
    ok, why = decide(OK, ["keep"], draft=False)
    assert not ok and "keep" in why


@pytest.mark.parametrize("path", [
    ".claude/settings.json", ".claude/hooks/pre.sh", ".github/workflows/agent-gate.yml",
    ".github/workflows/auto-merge.yml", "scripts/automerge_decide.py"])
def test_rule_files_stay_manual(path):
    ok, why = decide(OK + [path], [], draft=False)
    assert not ok and path in why


def test_deletions_or_migrations_stay_manual():
    ok, why = decide(OK + ["dbt_project/migrations/001.sql"], [], draft=False)
    assert not ok
    ok, why = decide(OK, [], draft=False, deleted=["src/x.py"])
    assert not ok and "delet" in why


def test_empty_file_list_is_not_eligible_fail_closed():
    assert decide([], [], draft=False)[0] is False


from scripts.automerge_decide import decide_files, head_matches, parse_files


def test_rename_away_from_protected_path_stays_manual():
    files = [{"filename": "docs/x.sh", "previous_filename": ".claude/hooks/x.sh", "status": "renamed"}]
    ok, why = decide_files(files, [], draft=False)
    assert not ok and ".claude/hooks/x.sh" in why


def test_removed_or_unknown_status_stays_manual():
    assert not decide_files([{"filename": "a.md", "status": "removed"}], [], False)[0]
    assert not decide_files([{"filename": "a.md", "status": "copied"}], [], False)[0]


def test_modified_and_added_are_eligible():
    fs = [{"filename": "docs/a.md", "status": "modified"}, {"filename": "docs/b.md", "status": "added"}]
    assert decide_files(fs, [], False) == (True, "eligible")


@pytest.mark.parametrize("path", [".github/CODEOWNERS", ".claude/agents/x.md", "tests/test_gate.py",
                                  "dbt_project/seeds/golden_questions.csv", "pyproject.toml", "scripts/other.py"])
def test_gate_and_rule_inputs_stay_manual(path):
    assert not decide_files([{"filename": path, "status": "modified"}], [], False)[0]


def test_head_must_equal_the_ci_tested_head():
    assert head_matches("abc", "abc")
    assert not head_matches("abc", "def")
    assert not head_matches("", "abc")


def test_parse_files_reads_one_json_object_per_line_and_refuses_3000():
    lines = '{"filename":"a","status":"added"}\n{"filename":"b","status":"added"}\n'
    assert [f["filename"] for f in parse_files(lines)] == ["a", "b"]
    with pytest.raises(ValueError):
        parse_files("\n".join('{"filename":"f%d","status":"added"}' % i for i in range(3000)))


@pytest.mark.parametrize("path", [
    "pytest.ini", "setup.cfg", "tox.ini", "conftest.py", "sitecustomize.py",
    "dbt_project/tests/assert_warehouse_matches_golden.sql", "dbt_project/dbt_project.yml",
    "dbt_project/models/schema.yml", "dbt_project/profiles.yml",
    "src/agent_says_no/data.json", "src/other_pkg/x.py", "src/agent_says_no/sub/x.py", "new_root_file.py",
    # the judge and anything that runs in the PR's own CI: a human merges it (review 2026-12-14)
    "src/agent_says_no/gate.py", "src/agent_says_no/compare.py", "src/agent_says_no/__init__.py", "src/agent_says_no/new_module.py",
    "dbt_project/models/golden_check.sql", "dbt_project/models/metrics.sql", "dbt_project/models/new_metric.sql"])
def test_anything_outside_the_allowlist_stays_manual(path):
    ok, why = decide_files([{"filename": path, "status": "modified"}], [], False)
    assert not ok and "not in allowlist" in why


@pytest.mark.parametrize("path", ["README.md", "docs/plans/x.md", "dbt_project/seeds/rentals.csv", "LICENSE",
                                  "dbt_project/seeds/metric_definitions.csv", "agent/semantic_model.yaml", "agent/agent_instructions.md"])
def test_docs_and_data_refresh_are_automatic(path):
    assert decide_files([{"filename": path, "status": "modified"}], [], False) == (True, "eligible")


def test_previous_filename_is_checked_on_its_own():
    # status 'modified' with a previous_filename outside the allowlist must still be refused
    f = [{"filename": "docs/a.md", "previous_filename": "tests/test_gate.py", "status": "modified"}]
    assert not decide_files(f, [], False)[0]


@pytest.mark.parametrize("path", [
    "docs/test_evil.py", "docs/conftest.py", "docs/run.sh", "docs/x.yml", "LICENSE.d/test_y.py", "LICENSE_x/conftest.py",
    "LICENSE.py", "README.md.d/conftest.py", "README.md.foo", "dbt_project/seeds/rentals.csv.yml",
    "dbt_project/seeds/rentals.csv.bak", "docs/../.github/x.md"])
def test_prefix_tricks_and_executable_docs_stay_manual(path):
    assert not decide_files([{"filename": path, "status": "added"}], [], False)[0]


@pytest.mark.parametrize("path", ["docs/guide.md", "docs/sub/dir/img.png", "docs/notes.txt", "README.md", "LICENSE",
                                  "dbt_project/seeds/rentals.csv"])
def test_exact_allowlist_entries_are_automatic(path):
    assert decide_files([{"filename": path, "status": "added"}], [], False)[0]


def test_pr_mixing_data_with_tests_or_ci_stays_manual():
    f = [{"filename": "agent/agent_instructions.md", "status": "modified"}, {"filename": "tests/test_gate.py", "status": "modified"}]
    assert not decide_files(f, [], False)[0]
    f = [{"filename": "agent/agent_instructions.md", "status": "modified"}, {"filename": ".github/workflows/agent-gate.yml", "status": "modified"}]
    assert not decide_files(f, [], False)[0]


@pytest.mark.parametrize("status", ["removed", "renamed"])
def test_generated_file_deletion_or_rename_stays_manual(status):
    f = [{"filename": "agent/agent_instructions.md", "status": status}]
    assert not decide_files(f, [], False)[0]


def test_generated_files_pr_that_is_a_draft_or_kept_stays_manual():
    f = [{"filename": "agent/agent_instructions.md", "status": "modified"}]
    assert not decide_files(f, [], True)[0] and not decide_files(f, ["keep"], False)[0]
