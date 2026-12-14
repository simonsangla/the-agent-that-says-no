"""The tolerance rule lives twice (SQL macro-free CASE in golden_check, Python within_tolerance). Both must agree on the boundary."""
import duckdb
import pytest
from agent_says_no.compare import within_tolerance

SQL = """select case when e = 0 then abs(a) <= t else abs(a - e) <= abs(e) * t end"""
CASES = [(100, 101, 0.01), (100, 101.01, 0.01), (100, 99, 0.01), (100, 98.99, 0.01), (0, 0.01, 0.01), (0, 0.011, 0.01),
         (417.0, 421.17, 0.01), (417.0, 421.18, 0.01), (60, 60, 0.0), (60, 61, 0.0)]


@pytest.mark.parametrize("e,a,t", CASES)
def test_sql_and_python_agree(e, a, t):
    sql = duckdb.connect().execute(f"{SQL} from (select {e}::double e, {a}::double a, {t}::double t)").fetchone()[0]
    assert sql == within_tolerance(e, a, t)


def test_golden_check_model_uses_the_same_expression():
    from pathlib import Path
    model = (Path(__file__).resolve().parents[1] / "dbt_project/models/golden_check.sql").read_text()
    assert "abs(m.actual_value - g.expected_value) <= abs(g.expected_value) * g.tolerance" in model
    assert "abs(m.actual_value) <= g.tolerance" in model
