import os, subprocess, sys
from pathlib import Path


def run_dbt_test(db: Path) -> subprocess.CompletedProcess:
    proj = db.parent / "dbt_project"
    env = dict(os.environ, DBT_PROFILES_DIR=str(proj), DBT_DUCKDB_PATH=str(db))
    return subprocess.run([str(Path(sys.executable).parent / "dbt"), "test", "--project-dir", str(proj)],
                          env=env, capture_output=True, text=True)


def test_dbt_test_passes_on_clean_data(clean_db):
    r = run_dbt_test(clean_db)
    assert r.returncode == 0, r.stdout


def test_dbt_test_fails_on_drifted_data(drifted_db):
    r = run_dbt_test(drifted_db)
    assert r.returncode != 0 and "assert_warehouse_matches_golden" in r.stdout
