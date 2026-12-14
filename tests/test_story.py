import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from scripts.build_story import graph_from_manifest, render_story
from scripts.collect_runs import collect

ROOT = Path(__file__).resolve().parents[1]
REVENUE_Q = "What is our total revenue in euros?"


def _run_cli(db, tmp_path, name):
    from agent_says_no.cli import main
    out = tmp_path / name
    main([str(db), str(out)])
    return out


def test_collect_records_the_real_replies_figures_and_registry(clean_db, drifted_db, tmp_path):
    clean = collect(clean_db, _run_cli(clean_db, tmp_path, "c.json"), tmp_path / "f1.jsonl")
    drift = collect(drifted_db, _run_cli(drifted_db, tmp_path, "d.json"), tmp_path / "f2.jsonl")
    assert clean["replies"][REVENUE_Q]["refused"] is False and clean["figures"]["total_revenue_eur"] == 417.0
    r = drift["replies"][REVENUE_Q]
    assert r["refused"] is True and "won't answer" in r["text"] and drift["figures"]["total_revenue_eur"] == 480.0
    assert drift["replies"]["How many rentals did we have?"]["refused"] is False
    assert drift["flags"] and drift["flags"][0]["metric"] == "total_revenue_eur"
    assert clean["flags"] == []


@pytest.fixture(scope="module")
def manifest():
    return {"nodes": {
        "seed.p.golden_questions": {"resource_type": "seed", "name": "golden_questions", "depends_on": {"nodes": []}},
        "seed.p.rentals": {"resource_type": "seed", "name": "rentals", "depends_on": {"nodes": []}},
        "model.p.metrics": {"resource_type": "model", "name": "metrics", "depends_on": {"nodes": ["seed.p.rentals"]}},
        "model.p.golden_check": {"resource_type": "model", "name": "golden_check",
                                 "depends_on": {"nodes": ["seed.p.golden_questions", "model.p.metrics"]}},
        "test.p.assert_warehouse_matches_golden": {"resource_type": "test", "name": "assert_warehouse_matches_golden",
                                                   "depends_on": {"nodes": ["model.p.golden_check"]}},
        "model.p.brand_new_model": {"resource_type": "model", "name": "brand_new_model", "depends_on": {"nodes": ["model.p.metrics"]}},
    }, "exposures": {"exposure.p.ai_agent": {"name": "ai_agent", "depends_on": {"nodes": ["model.p.golden_check"]}}}}


def test_graph_is_derived_from_the_manifest_not_drawn_by_hand(manifest):
    nodes, edges = graph_from_manifest(manifest)
    names = {n["name"] for n in nodes}
    assert names == {"golden_questions", "rentals", "metrics", "golden_check", "assert_warehouse_matches_golden", "brand_new_model", "ai_agent"}
    assert ("metrics", "golden_check") in edges and ("golden_check", "ai_agent") in edges
    assert {n["name"]: n["kind"] for n in nodes}["ai_agent"] == "exposure"


def test_generic_column_checks_do_not_clutter_the_diagram(manifest):
    m = json.loads(json.dumps(manifest))
    m["nodes"]["test.p.not_null_x"] = {"resource_type": "test", "name": "not_null_x", "test_metadata": {"name": "not_null"},
                                      "depends_on": {"nodes": ["model.p.metrics"]}}
    assert "not_null_x" not in {n["name"] for n in graph_from_manifest(m)[0]}


RUNS = {"clean": {"figures": {"total_revenue_eur": 417.0},
                  "replies": {REVENUE_Q: {"text": "417.0", "value": 417.0, "refused": False}}, "flags": [],
                  "registry": {"total_revenue_eur": {"status": "served", "reason": ""}}},
        "drill": {"figures": {"total_revenue_eur": 480.0},
                  "replies": {REVENUE_Q: {"text": "I won't answer on 'total_revenue_eur': the data shows 480.0 but the business expects 417.0 (tolerance 1%). I spotted a deviation, it may need correcting. Flag recorded for the data owner.", "value": None, "refused": True}},
                  "flags": [{"metric": "total_revenue_eur", "question": REVENUE_Q, "reason": "the data shows 480.0 but the business expects 417.0 (tolerance 1%)"}],
                  "registry": {"total_revenue_eur": {"status": "refused", "reason": "the data shows 480.0 but the business expects 417.0 (tolerance 1%)"}}}}


def test_story_shows_both_real_cases_with_the_numbers(manifest):
    html = render_story(manifest, RUNS)
    assert "417.0" in html and "480.0" in html and "REFUSED" in html and "ANSWERED" in html
    assert "brand_new_model" in html or "Brand new model" in html  # a node added to dbt appears in the diagram


def test_story_refusal_text_states_the_figures_once(manifest):
    html = render_story(manifest, RUNS)
    assert html.count("the business expects 417.0") == 1


def test_story_has_no_technical_vocabulary_in_visible_text(manifest):
    html = render_story(manifest, RUNS)
    visible = re.sub(r"<(style|script|svg).*?</\1>", "", html, flags=re.S)
    visible = re.sub(r"<[^>]+>", " ", visible)
    for word in ("seed", "dbt", "stub", "warehouse", "registry", "pipeline", "manifest"):
        assert word not in visible.lower(), word


def test_story_is_honest_about_the_limits(manifest):
    html = render_story(manifest, RUNS).lower()
    assert "simulated" in html and "not loaded into snowflake" in html and "github issue" in html


def test_story_escapes_text_from_the_data(manifest):
    runs = json.loads(json.dumps(RUNS))
    runs["drill"]["replies"][REVENUE_Q]["text"] = "<script>alert(1)</script>"
    assert "<script>alert(1)" not in render_story(manifest, runs)


def test_cli_writes_the_page(tmp_path, manifest):
    m = tmp_path / "m.json"; m.write_text(json.dumps(manifest))
    r = tmp_path / "r.json"; r.write_text(json.dumps(RUNS))
    out = tmp_path / "p" / "index.html"
    subprocess.run([sys.executable, str(ROOT / "scripts/build_story.py"), str(m), str(r), str(out)], check=True)
    assert "The agent that says no" in out.read_text()


def test_story_refuses_to_render_a_clean_column_that_is_not_clean(manifest):
    runs = json.loads(json.dumps(RUNS))
    runs["clean"]["replies"][REVENUE_Q] = RUNS["drill"]["replies"][REVENUE_Q]
    with pytest.raises(ValueError):
        render_story(manifest, runs)


def test_story_refuses_to_render_when_the_drill_shows_no_refusal(manifest):
    runs = json.loads(json.dumps(RUNS))
    runs["drill"]["registry"] = RUNS["clean"]["registry"]
    runs["drill"]["replies"][REVENUE_Q] = RUNS["clean"]["replies"][REVENUE_Q]
    with pytest.raises(ValueError):
        render_story(manifest, runs)


def test_story_claims_only_what_a_recorded_run_shows(manifest):
    html = render_story(manifest, RUNS)
    assert "checks are green" not in html and "checks are red" not in html
    assert "On the main branch, a gap also opens a GitHub issue" in html
    assert "a GitHub issue is opened" not in html
    assert "fails" in html and "refuses that question" in html


def test_empty_manifest_still_renders(manifest):
    assert "<svg" in render_story({"nodes": {}}, RUNS)
