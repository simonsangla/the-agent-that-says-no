-- Warehouse side of the comparison: one row per business metric.
select 'total_revenue_eur' as metric, round(sum(price_eur), 2)::double as actual_value from {{ ref('rentals') }}
union all select 'rentals_count', count(*)::double from {{ ref('rentals') }}
union all select 'avg_duration_min', round(avg(duration_min), 2)::double from {{ ref('rentals') }}
union all select 'active_riders', count(distinct rider_id)::double from {{ ref('rentals') }}
