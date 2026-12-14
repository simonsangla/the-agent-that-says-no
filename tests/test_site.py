import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from scripts.build_site import edges_from_manifest, render_site

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def manifest(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("parse")
    env = dict(os.environ, DBT_PROFILES_DIR=str(ROOT / "dbt_project"), DBT_DUCKDB_PATH=str(tmp / "p.duckdb"))
    r = subprocess.run([str(Path(sys.executable).parent / "dbt"), "parse", "--project-dir", str(ROOT / "dbt_project"),
                        "--target-path", str(tmp / "target")], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return json.loads((tmp / "target" / "manifest.json").read_text())


def names(edges):
    return {(a.split(".")[-1], b.split(".")[-1]) for a, b in edges}


def test_lineage_from_dbt_manifest(manifest):
    e = names(edges_from_manifest(manifest))
    assert ("golden_questions", "golden_check") in e
    assert ("metrics", "golden_check") in e
    assert ("rentals", "metrics") in e
    assert ("golden_check", "assert_warehouse_matches_golden") in e


REG = {"total_revenue_eur": {"status": "refused", "reason": "warehouse 480.0 vs expected 417.0 (tolerance 1%)"},
       "rentals_count": {"status": "served", "reason": ""}}


def test_page_shows_each_metric_state_and_reason(manifest):
    html = render_site(manifest, REG)
    assert "total_revenue_eur" in html and "REFUSED" in html and "warehouse 480.0 vs expected 417.0" in html
    assert "rentals_count" in html and "SERVED" in html


def test_page_has_the_chain_seed_model_test_agent(manifest):
    html = render_site(manifest, REG)
    for node in ("golden_questions", "golden_check", "assert_warehouse_matches_golden", "agent: serve or refuse + flag"):
        assert node in html
    assert "<svg" in html


def test_reason_is_html_escaped(manifest):
    html = render_site(manifest, {"m": {"status": "refused", "reason": "<script>alert(1)</script>"}})
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html


def test_no_registry_means_nothing_is_shown_as_served(manifest):
    html = render_site(manifest, {})
    assert "SERVED" not in html and "no registry" in html.lower()


def test_layers_put_every_source_left_of_its_target(manifest):
    from scripts.build_site import _layers
    edges = [(a.split(".")[-1], b.split(".")[-1]) for a, b in edges_from_manifest(manifest)] + [("golden_check", "registry")]
    d = _layers(edges)
    assert all(d[a] < d[b] for a, b in edges)


def test_chain_goes_through_the_registry_to_the_agent(manifest):
    html = render_site(manifest, REG)
    assert "registry.json (served / refused)" in html


def test_status_is_escaped_too(manifest):
    html = render_site(manifest, {"m": {"status": "<b>x", "reason": ""}})
    assert "<b>x" not in html


def test_public_page_has_no_link_to_the_raw_dbt_docs(manifest):
    assert "dbt-docs" in render_site(manifest, REG)
    assert "dbt-docs" not in render_site(manifest, REG, docs_link=False)


def test_cli_public_flag_drops_docs_link(tmp_path):
    import json, subprocess, sys
    m = tmp_path / "m.json"; m.write_text(json.dumps({"nodes": {}, "sources": {}, "parent_map": {}}))
    r = tmp_path / "r.json"; r.write_text("{}")
    out = tmp_path / "p" / "index.html"
    root = Path(__file__).resolve().parents[1]
    subprocess.run([sys.executable, str(root / "scripts/build_site.py"), str(m), str(r), str(out), "--public"], check=True)
    assert "dbt-docs" not in out.read_text()
