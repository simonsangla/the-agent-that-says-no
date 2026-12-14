from agent_says_no.gate import evaluate_warehouse


def test_clean_data_serves_every_metric(clean_db):
    reg = evaluate_warehouse(clean_db)
    assert reg.metrics() == ["active_riders", "avg_duration_min", "rentals_count", "total_revenue_eur"]
    assert all(reg.is_served(m) for m in reg.metrics())


def test_drift_refuses_only_the_affected_metric_with_reason(drifted_db):
    reg = evaluate_warehouse(drifted_db)
    assert not reg.is_served("total_revenue_eur")
    assert "expects" in reg.reason("total_revenue_eur") and "the data shows" in reg.reason("total_revenue_eur")
    assert reg.is_served("rentals_count")
    assert reg.is_served("active_riders")
