-- Business-signed expected values (seed golden_questions) vs the warehouse.
select
  g.metric, g.question_id, g.expected_value::double as expected_value, m.actual_value, g.tolerance::double as tolerance,
  coalesce(
    case when g.expected_value = 0 then abs(m.actual_value) <= g.tolerance
         else abs(m.actual_value - g.expected_value) <= abs(g.expected_value) * g.tolerance end,
    false) as ok
from {{ ref('golden_questions') }} g
left join {{ ref('metrics') }} m using (metric)
