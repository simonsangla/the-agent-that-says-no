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


def test_serve_never_overwrites_a_refusal():
    r = Registry({})
    r.refuse("revenue", "warehouse deviates")
    r.serve("revenue")
    assert not r.is_served("revenue")


def test_second_refusal_keeps_first_reason_and_adds_the_second():
    r = Registry({})
    r.refuse("revenue", "warehouse 1 vs expected 2")
    r.refuse("revenue", "agent answered 3 vs expected 2")
    assert r.reason("revenue").startswith("warehouse 1 vs expected 2")
    assert "agent answered 3" in r.reason("revenue")


def test_missing_registry_file_is_fail_closed(tmp_path):
    r = Registry.load_or_closed(tmp_path / "nope.json")
    assert not r.is_served("anything")
