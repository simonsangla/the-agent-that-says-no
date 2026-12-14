"""Warehouse gate: read the dbt model `golden_check` and build the per-metric registry."""
import duckdb
from .registry import Registry


def _rows(db, sql):
    con = duckdb.connect(str(db), read_only=True)
    try:
        cur = con.execute(sql)
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]
    finally:
        con.close()


def load_golden(db) -> list[dict]:
    return _rows(db, "select question_id, metric, question, expected_value, tolerance from golden_questions order by question_id")


def evaluate_warehouse(db) -> Registry:
    reg = Registry({})
    for r in _rows(db, "select * from golden_check order by metric"):
        if r["ok"]:
            reg.serve(r["metric"])
        else:
            reg.refuse(r["metric"], f"the data shows {r['actual_value']} but the business expects {r['expected_value']} (tolerance {r['tolerance']:.0%})")
    return reg
