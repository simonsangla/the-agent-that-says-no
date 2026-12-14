from agent_says_no.registry import Registry


def test_unknown_metric_is_refused_fail_closed():
    r = Registry({})
    assert not r.is_served("revenue")


def test_refuse_then_serve_roundtrip(tmp_path):
    r = Registry({})
    r.refuse("revenue", "warehouse 120.0 vs expected 100.0 (tol 1%)")
    r.serve("rentals")
    p = tmp_path / "reg.json"
    r.save(p)
    r2 = Registry.load(p)
    assert not r2.is_served("revenue")
    assert r2.reason("revenue").startswith("warehouse 120.0")
    assert r2.is_served("rentals")
