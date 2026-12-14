# The agent that says no

An analytics agent that refuses to answer on a metric whose warehouse result no longer matches what the business signed off, says why, and records a flag. **This is a demo: the agent is a deterministic stub on fictional data (DuckDB), not a deployed service.**

## How it works
1. **Golden questions** are a dbt seed (`dbt_project/seeds/golden_questions.csv`): question, metric, expected value, tolerance. The business owns them.
2. **Warehouse gate**: dbt model `golden_check` compares the warehouse with the expected values; `dbt test` fails on the first deviation.
3. **Agent eval**: every golden question is asked several times; all answers must be within tolerance (numeric comparison, no LLM judge).
4. **Per-metric registry** (served / refused + reason, fail closed). The serving agent reads it: a refused metric gets no number, a reason and a flag in `flags.jsonl`; other metrics keep being served.
5. **CI** (`.github/workflows/agent-gate.yml`) runs on code changes, on seed changes, on a `repository_dispatch: data-refresh` event and daily. In this demo the warehouse is rebuilt from the committed seed, so the dispatch path is declared, not yet wired to a real refreshing pipeline (point `dbt run` at your real source for that).

Example of a refusal: `I won't answer on 'total_revenue_eur': the data shows 4170.0 but the business expects 417.0 (tolerance 1%). I spotted a deviation, it may need correcting. Flag recorded for the data owner.`

## Run it
```
python -m venv .venv && . .venv/bin/activate && pip install -e . pytest
python -m pytest -q
```
Fictional bike-rental data, DuckDB, deterministic stub agent behind an `Agent` interface (a Cortex adapter fits there later). No Snowflake credits.

## Prior art
- Snowflake cookbook "Agent CI/CD with dbt" (versioned agent, eval gate blocks the merge): https://docs.snowflake.com/en/developer-guide/cortex-ai-cookbook/agent-ci-cd-with-dbt
- Related Snowflake material to check before relying on it: quickstart `semantic-view-eval-cicd`, Cortex Agent evaluations, the `dbt_semantic_view` package (links not verified here).

What is different here: refusal at serving time per metric (not only a merge gate), shown with a stub, a data-refresh trigger, business-owned golden questions with numeric tolerance, and the agent flagging the deviation itself (as a record, for now).

## License
MIT, see `LICENSE`.
