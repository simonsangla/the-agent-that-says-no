from agent_says_no.agent import eval_agent
from agent_says_no.gate import evaluate_warehouse, load_golden
from agent_says_no.llm_agent import LLMAgent

Q_REV = "What is our total revenue in euros?"
SEMANTIC = "metrics:\n- name: total_revenue_eur\n  question: " + Q_REV + "\n"


class FakeWriter:
    """Stands in for the model: returns a fixed SQL text, no network."""
    def __init__(self, sql):
        self.sql, self.seen = sql, []

    def write_sql(self, question, semantic):
        self.seen.append((question, semantic))
        return self.sql


def test_llm_agent_runs_the_sql_the_model_wrote(clean_db):
    w = FakeWriter("select actual_value from metrics where metric = 'total_revenue_eur'")
    assert LLMAgent(clean_db, SEMANTIC, w).answer(Q_REV) == 417.0
    assert w.seen == [(Q_REV, SEMANTIC)]  # the agent is given the semantic file and the question


def test_llm_agent_refuses_anything_but_a_read(clean_db, tmp_path):
    import shutil
    import duckdb
    db = tmp_path / "copy.duckdb"  # a copy: the write attempt must not touch the shared fixture
    shutil.copy(clean_db, db)
    w = FakeWriter("create table pwned as select 1 as x")
    assert LLMAgent(db, SEMANTIC, w).answer(Q_REV) is None
    con = duckdb.connect(str(db), read_only=True)
    try:
        assert con.execute("select count(*) from information_schema.tables where table_name = 'pwned'").fetchone()[0] == 0
    finally:
        con.close()


def test_llm_agent_wrong_sql_is_refused_by_the_expected_value_check(clean_db):
    golden = load_golden(clean_db)
    reg = evaluate_warehouse(clean_db)
    wrong = FakeWriter("select 2 * actual_value from metrics where metric = 'total_revenue_eur'")
    eval_agent(LLMAgent(clean_db, SEMANTIC, wrong), golden, reg, tries=1)
    assert not reg.is_served("total_revenue_eur")


def test_mutation_wrong_semantic_file_is_refused(clean_db):
    """The writer follows the semantic file it is given. A faulty definition (revenue doubled) must be refused."""
    from agent_says_no.llm_agent import SqlWriter

    class FollowsSemantic(SqlWriter):
        def write_sql(self, question, semantic):
            factor = 2 if "factor: 2" in semantic else 1
            return f"select {factor} * actual_value from metrics where metric = 'total_revenue_eur'"

    faulty = SEMANTIC + "  factor: 2\n"
    golden = load_golden(clean_db)
    reg = evaluate_warehouse(clean_db)
    eval_agent(LLMAgent(clean_db, faulty, FollowsSemantic()), golden, reg, tries=1)
    assert not reg.is_served("total_revenue_eur")
    assert "the assistant answered 834.0" in reg.reason("total_revenue_eur")
    ok = evaluate_warehouse(clean_db)
    eval_agent(LLMAgent(clean_db, SEMANTIC, FollowsSemantic()), golden, ok, tries=1)
    assert ok.is_served("total_revenue_eur")
