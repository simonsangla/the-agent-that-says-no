import json
from agent_says_no.agent import ServingAgent, StubAgent
from agent_says_no.cli import main
from agent_says_no.registry import Registry

GOLD = [{"question_id": "Q1", "metric": "m", "question": "q?", "expected_value": 1.0, "tolerance": 0.0}]


class NoneAgent:
    def answer(self, q):
        return None


class CountingAgent:
    def __init__(self):
        self.calls = 0

    def answer(self, q):
        self.calls += 1
        return 1.0


def test_serving_agent_calls_inner_once(tmp_path):
    reg = Registry({}); reg.serve("m")
    inner = CountingAgent()
    r = ServingAgent(inner, reg, GOLD, tmp_path / "f").ask("q?")
    assert inner.calls == 1 and r.value == 1.0


def test_serving_agent_refuses_when_inner_returns_none(tmp_path):
    reg = Registry({}); reg.serve("m")
    r = ServingAgent(NoneAgent(), reg, GOLD, tmp_path / "f").ask("q?")
    assert r.refused and r.value is None


def test_unknown_question_is_refused_without_claiming_a_deviation(tmp_path):
    reg = Registry({})
    r = ServingAgent(NoneAgent(), reg, GOLD, tmp_path / "f").ask("something else")
    assert r.refused and "deviation" not in r.text
    assert json.loads((tmp_path / "f").read_text())["metric"] is None


def test_stub_agent_returns_none_when_metric_missing(clean_db):
    a = StubAgent(clean_db)
    a.q2m["ghost?"] = "ghost_metric"
    assert a.answer("ghost?") is None


def test_cli_exit_0_on_clean_and_registry_written(clean_db, tmp_path):
    out = tmp_path / "reg.json"
    assert main([str(clean_db), str(out)]) == 0
    assert json.loads(out.read_text())["total_revenue_eur"]["status"] == "served"


def test_cli_exit_1_when_agent_biased(clean_db, tmp_path):
    assert main([str(clean_db), str(tmp_path / "r.json"), "total_revenue_eur=1.2"]) == 1


def test_cli_exit_2_when_no_golden_rows(tmp_path):
    import duckdb
    db = tmp_path / "e.duckdb"
    con = duckdb.connect(str(db))
    con.execute("create table golden_check(metric varchar, question_id varchar, expected_value double, actual_value double, tolerance double, ok boolean)")
    con.execute("create table golden_questions(question_id varchar, metric varchar, question varchar, expected_value double, tolerance double)")
    con.execute("create table metrics(metric varchar, actual_value double)")
    con.close()
    assert main([str(db), str(tmp_path / "r.json")]) == 2


def test_two_golden_rows_on_one_metric_one_failing_refuses_it(tmp_path):
    import duckdb
    from agent_says_no.gate import evaluate_warehouse
    db = tmp_path / "e.duckdb"
    con = duckdb.connect(str(db))
    con.execute("create table golden_check(metric varchar, question_id varchar, expected_value double, actual_value double, tolerance double, ok boolean)")
    con.execute("insert into golden_check values ('m','Q1',1,2,0.01,false),('m','Q2',2,2,0.01,true)")
    con.close()
    assert not evaluate_warehouse(db).is_served("m")
