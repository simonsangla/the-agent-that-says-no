-- dbt test: fails (returns rows) as soon as one metric deviates from what the business signed off.
select * from {{ ref('golden_check') }} where not ok
