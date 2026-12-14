import pytest
from agent_says_no.registry import Registry


def refused():
    r = Registry({})
    r.refuse("total_revenue_eur", "the data shows 480.0 but the business expects 417.0 (tolerance 1%)")
    return r


def test_lift_needs_a_named_signer():
    r = refused()
    with pytest.raises(ValueError):
        r.lift("total_revenue_eur", signed_by="", validated_value=480.0, warehouse_value=480.0, tolerance=0.01)
    assert not r.is_served("total_revenue_eur")


def test_lift_refused_when_the_signed_value_is_not_the_warehouse_value():
    r = refused()
    with pytest.raises(ValueError):
        r.lift("total_revenue_eur", signed_by="Finance", validated_value=417.0, warehouse_value=480.0, tolerance=0.01)
    assert not r.is_served("total_revenue_eur")


def test_lift_serves_when_a_named_signer_validates_the_warehouse_value():
    r = refused()
    r.lift("total_revenue_eur", signed_by="Finance", validated_value=480.0, warehouse_value=480.0, tolerance=0.01)
    assert r.is_served("total_revenue_eur")
    assert r.reason("total_revenue_eur") == ""


def test_default_serve_still_never_lifts_a_refusal():
    r = refused()
    r.serve("total_revenue_eur")
    assert not r.is_served("total_revenue_eur")
