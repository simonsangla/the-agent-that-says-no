import yaml
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / ".github/workflows/pages.yml"
GATE = ROOT / ".github/workflows/agent-gate.yml"


def load(p):
    d = yaml.safe_load(p.read_text())
    d["on"] = d.get("on", d.get(True))
    return d


def test_pages_workflow_deploys_only_from_main_and_never_from_a_pull_request():
    wf = load(PAGES)
    assert wf["on"]["workflow_run"]["workflows"] == ["agent-gate"]
    cond = wf["jobs"]["deploy"]["if"]
    assert "conclusion == 'success'" in cond and "head_branch == 'main'" in cond
    assert "event != 'pull_request'" in cond


def test_pages_permissions_are_minimal_and_deploy_uses_the_pages_action():
    wf = load(PAGES)
    assert wf["permissions"] == {"contents": "read", "pages": "write", "id-token": "write", "actions": "read"}
    uses = [s.get("uses", "") for s in wf["jobs"]["deploy"]["steps"]]
    assert any(u.startswith("actions/deploy-pages") for u in uses)
    assert any(u.startswith("actions/upload-pages-artifact") for u in uses)


def test_gate_builds_a_public_folder_without_raw_dbt_json():
    steps = load(GATE)["jobs"]["gate"]["steps"]
    run = next(s for s in steps if s.get("name", "").startswith("Drill run"))["run"]
    assert "build_story.py" in run and "test \"$rc\" -eq 1" in run
    assert "public/index.html" in run and "--public" not in run
    pub = next(s for s in steps if s.get("with", {}).get("name") == "pages")
    assert pub["with"]["path"] == "public" and pub.get("if") == "always()"
    assert "manifest.json" not in pub["with"]["path"]
