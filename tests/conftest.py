import os, shutil, subprocess, sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]


def build_warehouse(workdir: Path, mutate_rentals=None) -> Path:
    """Copy the dbt project, optionally corrupt the data, run dbt seed+run, return the duckdb path."""
    proj = workdir / "dbt_project"
    shutil.copytree(ROOT / "dbt_project", proj)
    if mutate_rentals:
        f = proj / "seeds" / "rentals.csv"
        f.write_text(mutate_rentals(f.read_text()))
    env = dict(os.environ, DBT_PROFILES_DIR=str(proj), DBT_DUCKDB_PATH=str(workdir / "wh.duckdb"))
    dbt = str(Path(sys.executable).parent / "dbt")
    for cmd in (["seed"], ["run"]):
        r = subprocess.run([dbt, *cmd, "--project-dir", str(proj)], env=env, capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
    return workdir / "wh.duckdb"


@pytest.fixture(scope="session")
def clean_db(tmp_path_factory):
    return build_warehouse(tmp_path_factory.mktemp("clean"))


@pytest.fixture
def drifted_db(tmp_path):
    # a refresh duplicates every price x10 on one row: revenue drifts, counts do not
    def corrupt(t):
        lines = t.splitlines()
        h, rows = lines[0], lines[1:]
        cols = rows[0].split(",")
        cols[4] = str(float(cols[4]) * 10)
        rows[0] = ",".join(cols)
        return "\n".join([h, *rows]) + "\n"
    return build_warehouse(tmp_path, corrupt)
