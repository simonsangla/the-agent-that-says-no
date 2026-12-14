-- One row per business question: what the agent may answer, who owns it, and the signed expected value.
select
  g.metric, g.question_id, g.question, d.description, d.owner, d.unit,
  g.expected_value::double as expected_value, g.tolerance::double as tolerance
from {{ ref('golden_questions') }} g
left join {{ ref('metric_definitions') }} d using (metric)
