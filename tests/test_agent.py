import json
from agent_says_no.agent import StubAgent, ServingAgent, eval_agent
from agent_says_no.gate import evaluate_warehouse, load_golden

Q_REV = "What is our total revenue in euros?"


def test_stub_agent_answers_from_warehouse(clean_db):
    assert StubAgent(clean_db).answer(Q_REV) > 0


def test_eval_agent_passes_when_faithful_and_refuses_metric_when_not(clean_db):
    golden = load_golden(clean_db)
    reg = evaluate_warehouse(clean_db)
    eval_agent(StubAgent(clean_db), golden, reg, tries=3)
    assert reg.is_served("total_revenue_eur")
    eval_agent(StubAgent(clean_db, bias={"total_revenue_eur": 1.2}), golden, reg, tries=3)
    assert not reg.is_served("total_revenue_eur")
    assert "the assistant answered" in reg.reason("total_revenue_eur")
    assert reg.is_served("rentals_count")


def test_serving_agent_answers_when_served(clean_db, tmp_path):
    reg = evaluate_warehouse(clean_db)
    a = ServingAgent(StubAgent(clean_db), reg, load_golden(clean_db), tmp_path / "flags.jsonl")
    r = a.ask(Q_REV)
    assert not r.refused and r.value > 0
    assert not (tmp_path / "flags.jsonl").exists()


def test_serving_agent_refuses_says_why_and_flags(drifted_db, tmp_path):
    reg = evaluate_warehouse(drifted_db)
    flags = tmp_path / "flags.jsonl"
    a = ServingAgent(StubAgent(drifted_db), reg, load_golden(drifted_db), flags)
    r = a.ask(Q_REV)
    assert r.refused and r.value is None
    assert "total_revenue_eur" in r.text and "expects" in r.text
    assert "I spotted a deviation" in r.text
    rec = json.loads(flags.read_text().splitlines()[0])
    assert rec["metric"] == "total_revenue_eur" and rec["question"] == Q_REV
    # other metrics keep being served
    assert not a.ask("How many rentals did we have?").refused


def test_a_metric_already_refused_by_the_data_is_not_explained_twice(drifted_db):
    golden = load_golden(drifted_db)
    reg = evaluate_warehouse(drifted_db)
    before = reg.reason("total_revenue_eur")
    eval_agent(StubAgent(drifted_db), golden, reg, tries=3)
    assert reg.reason("total_revenue_eur") == before and "assistant answered" not in before
