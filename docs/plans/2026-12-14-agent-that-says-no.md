# Plan: the agent that says no

Goal: an analytics agent that REFUSES to answer on a metric whose warehouse result no longer matches what the business signed off, says why, and FLAGS the deviation.

- [x] 1. Fictional bike-rental dbt + DuckDB project, deterministic stub agent behind an `Agent` interface (Cortex adapter later).
- [x] 2. Golden questions = dbt seed (metric, expected value, tolerance). `dbt test` compares warehouse vs expected.
- [x] 3. Agent eval: ask each golden question N times, compare numerically (tolerance, no LLM judge).
- [x] 4. Per-metric registry (served/refused + reason). Serving agent reads it, refuses, writes a flag.
- [x] 5. GitHub Actions on code push AND on data refresh (`repository_dispatch: data-refresh`, seeds path, schedule).

Prior art (cited, not redone): Snowflake cookbook "Agent CI/CD with dbt" (merge gate), quickstart semantic-view-eval-cicd, Cortex Agent evaluations, dbt_semantic_view.
New here: refusal in production per metric, data-refresh trigger, business-owned golden questions, the agent as alert channel.
Rules: fictional data only, no client names, zero Snowflake credits, TDD (red/green/mutation as separate commits).
