import pytest
from scripts.automerge_decide import decide

OK = ["src/agent_says_no/gate.py", "README.md"]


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
