import json
import subprocess
import sys
from pathlib import Path

import yaml

from agent_says_no.agent import Reply, ServingAgent, StubAgent
from agent_says_no.gate import _rows, load_golden
from agent_says_no.registry import Registry
from agent_says_no.semantic import allowed_metrics, render
from tests.conftest import build_warehouse
from tests.test_dbt_test import run_dbt_test

ROOT = Path(__file__).resolve().parents[1]


def test_agent_semantic_model_has_one_row_per_golden_metric_with_owner_and_description(clean_db):
    rows = _rows(clean_db, "select * from agent_semantic order by metric")
    assert [r["metric"] for r in rows] == ["active_riders", "avg_duration_min", "rentals_count", "total_revenue_eur"]
    assert all(r["owner"] and r["description"] and r["expected_value"] is not None for r in rows)


def test_render_semantic_file_is_derived_from_the_rules(clean_db):
    sem, instr = render(clean_db)
    doc = yaml.safe_load(sem)
    m = {x["name"]: x for x in doc["metrics"]}
    assert set(m) == {"active_riders", "avg_duration_min", "rentals_count", "total_revenue_eur"}
    assert m["total_revenue_eur"]["expected_value"] == 417.0 and m["total_revenue_eur"]["owner"]
    assert "Generated" in sem.splitlines()[0]
    for name in m:
        assert name in instr
    assert "refuse" in instr.lower()


def test_render_is_deterministic(clean_db):
    assert render(clean_db) == render(clean_db)


def test_committed_agent_files_match_what_the_rules_generate(clean_db):
    sem, instr = render(clean_db)
    assert (ROOT / "agent/semantic_model.yaml").read_text() == sem
    assert (ROOT / "agent/agent_instructions.md").read_text() == instr


def test_allowed_metrics_are_read_back_from_the_generated_instructions(clean_db):
    _, instr = render(clean_db)
    assert allowed_metrics(instr) == {"active_riders", "avg_duration_min", "rentals_count", "total_revenue_eur"}


def test_agent_refuses_a_metric_missing_from_its_instructions(clean_db, tmp_path):
    reg = Registry.load_or_closed(tmp_path / "none.json")
    golden = load_golden(clean_db)
    for g in golden:
        reg.serve(g["metric"])
    flags = tmp_path / "flags.jsonl"
    agent = ServingAgent(StubAgent(clean_db), reg, golden, flags, allowed={"rentals_count"})
    assert agent.ask("How many rentals did we have?").refused is False
    r = agent.ask("What is our total revenue in euros?")
    assert r.refused and "instructions" in r.text
    assert "total_revenue_eur" in flags.read_text()


def test_dbt_test_fails_when_a_golden_metric_has_no_definition(tmp_path):
    db = build_warehouse(tmp_path)
    seed = tmp_path / "dbt_project/seeds/metric_definitions.csv"
    lines = [l for l in seed.read_text().splitlines() if not l.startswith("active_riders,")]
    seed.write_text("\n".join(lines) + "\n")
    import os
    env = dict(os.environ, DBT_PROFILES_DIR=str(tmp_path / "dbt_project"), DBT_DUCKDB_PATH=str(db))
    dbt = str(Path(sys.executable).parent / "dbt")
    for cmd in ("seed", "run"):
        b = subprocess.run([dbt, cmd, "--project-dir", str(tmp_path / "dbt_project")], env=env, capture_output=True, text=True)
        assert b.returncode == 0, b.stdout
    r = run_dbt_test(db)
    assert r.returncode != 0 and "assert_every_golden_metric_is_defined" in r.stdout


def _run_cli(db, tmp_path, *extra):
    from agent_says_no.cli import main
    out = tmp_path / "reg.json"
    rc = main([str(db), str(out), *extra])
    return rc, json.loads(out.read_text())


def test_running_agent_refuses_a_metric_its_instructions_do_not_list(clean_db, tmp_path):
    instr = tmp_path / "i.md"
    instr.write_text("## Allowed metrics\n- `rentals_count`: x\n")
    rc, reg = _run_cli(clean_db, tmp_path, "--instructions", str(instr))
    assert rc == 1
    assert reg["rentals_count"]["status"] == "served"
    assert reg["total_revenue_eur"]["status"] == "refused" and "instructions" in reg["total_revenue_eur"]["reason"]


def test_running_agent_without_an_instructions_file_serves_nothing(clean_db, tmp_path):
    rc, reg = _run_cli(clean_db, tmp_path, "--instructions", str(tmp_path / "missing.md"))
    assert rc == 1 and all(r["status"] == "refused" for r in reg.values())
    assert all("instructions" in r["reason"] for r in reg.values())


def test_running_agent_reads_the_committed_instructions_by_default(clean_db, tmp_path):
    rc, reg = _run_cli(clean_db, tmp_path)
    assert rc == 0 and all(r["status"] == "served" for r in reg.values())
