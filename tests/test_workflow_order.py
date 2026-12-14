import yaml
from pathlib import Path

WF = Path(__file__).resolve().parents[1] / ".github/workflows/agent-gate.yml"


def steps():
    return [s.get("name", s.get("uses", "")) for s in yaml.safe_load(WF.read_text())["jobs"]["gate"]["steps"]]


def test_data_gate_runs_before_the_unit_tests_so_a_data_drift_is_named_by_dbt():
    names = steps()
    dbt = next(i for i, n in enumerate(names) if n.startswith("dbt test"))
    pytest_ = next(i for i, n in enumerate(names) if "tests" in n.lower() and not n.startswith("dbt"))
    assert dbt < pytest_


def test_registry_step_always_runs():
    raw = yaml.safe_load(WF.read_text())["jobs"]["gate"]["steps"]
    reg = next(s for s in raw if "registry" in s.get("name", ""))
    assert reg.get("if") == "always()"


def test_ci_builds_and_uploads_the_static_site_after_the_registry():
    names = steps()
    reg = next(i for i, n in enumerate(names) if "registry" in n.lower() and "write" in n.lower())
    site = next(i for i, n in enumerate(names) if n.startswith("Static site"))
    assert site > reg
    raw = yaml.safe_load(WF.read_text())["jobs"]["gate"]["steps"]
    up = [s for s in raw if s.get("with", {}).get("name") == "site"]
    assert up and up[0].get("if") == "always()"


def test_site_step_uses_an_absolute_dbt_target_path_and_hides_no_failure():
    raw = yaml.safe_load(WF.read_text())["jobs"]["gate"]["steps"]
    run = next(s for s in raw if s.get("name", "").startswith("Static site"))["run"]
    assert '--target-path "$PWD/site-build"' in run  # dbt resolves a relative target path against the project dir
    assert "|| true" not in run and "|| dbt parse" not in run
