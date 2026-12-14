from agent_says_no.llm_agent import SqlWriter
from scripts.real_agent_check import check

Q = "What is our total revenue in euros?"
SEM = "metrics:\n- name: total_revenue_eur\n"


class Writer(SqlWriter):
    def __init__(self, sql):
        self.sql = sql

    def write_sql(self, question, semantic):
        return self.sql


def test_check_passes_on_the_signed_value(clean_db):
    r = check(clean_db, SEM, Q, 417.0, 0.01, Writer("select actual_value from metrics where metric = 'total_revenue_eur'"))
    assert r["ok"] and r["got"] == 417.0


def test_check_fails_on_a_wrong_answer(clean_db):
    r = check(clean_db, SEM, Q, 417.0, 0.01, Writer("select 1.2 * actual_value from metrics where metric = 'total_revenue_eur'"))
    assert not r["ok"]
