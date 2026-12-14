# The agent that says no

An analytics agent that refuses to answer on a metric whose warehouse result no longer matches what the business signed off, says why, and raises a flag. The agent is also an alert channel.

## How it works
1. **Golden questions** are a dbt seed (`dbt_project/seeds/golden_questions.csv`): question, metric, expected value, tolerance. The business owns them.
2. **Warehouse gate**: dbt model `golden_check` compares the warehouse with the expected values; `dbt test` fails on the first deviation.
3. **Agent eval**: every golden question is asked several times; all answers must be within tolerance (numeric comparison, no LLM judge).
4. **Per-metric registry** (served / refused + reason, fail closed). The serving agent reads it: a refused metric gets no number, a reason and a flag in `flags.jsonl`; other metrics keep being served.
5. **CI** (`.github/workflows/agent-gate.yml`) runs on code changes AND on data refresh (`repository_dispatch: data-refresh`, daily schedule).

Example of a refusal: `I won't answer on 'total_revenue_eur': warehouse 4170.0 vs expected 417.0 (tolerance 1%). I spotted a deviation, it may need correcting. Flag raised for the data owner.`

## Run it
```
python -m venv .venv && . .venv/bin/activate && pip install -e . pytest
python -m pytest -q
```
Fictional bike-rental data, DuckDB, deterministic stub agent behind an `Agent` interface (a Cortex adapter fits there later). No Snowflake credits.

## Prior art
- Snowflake cookbook "Agent CI/CD with dbt" (versioned agent, eval gate blocks the merge): https://docs.snowflake.com/en/developer-guide/cortex-ai-cookbook/agent-ci-cd-with-dbt
- Quickstart semantic-view-eval-cicd, Cortex Agent evaluations, dbt_semantic_view package.

What is different here: refusal in production per metric (not only a merge gate), a data-refresh trigger, business-owned golden questions with numeric tolerance, and the agent flagging the deviation itself.
