-- A business question without a definition or owner must not reach the agent.
select g.metric from {{ ref('golden_questions') }} g
left join {{ ref('metric_definitions') }} d using (metric)
where d.metric is null
