import json
import subprocess
import yaml
from pathlib import Path
from scripts import open_alerts as a

ROOT = Path(__file__).resolve().parents[1]
REG = {"total_revenue_eur": {"status": "refused", "reason": "warehouse 480.0 vs expected 417.0 (tolerance 1%)"},
       "rentals_count": {"status": "served", "reason": ""}}


def test_a_refused_metric_opens_one_alert_with_the_reason():
    to_open, to_close = a.plan(REG, {})
    assert [t for t, _ in to_open] == ["Agent refuses: total_revenue_eur"]
    assert "480.0 vs expected 417.0" in to_open[0][1] and to_close == []


def test_no_duplicate_alert_while_one_is_open():
    to_open, _ = a.plan(REG, {"Agent refuses: total_revenue_eur": 12})
    assert to_open == []


def test_alert_is_closed_when_the_metric_is_served_again():
    reg = {"total_revenue_eur": {"status": "served", "reason": ""}}
    to_open, to_close = a.plan(reg, {"Agent refuses: total_revenue_eur": 12})
    assert to_open == [] and to_close == [12]


def test_alerts_of_other_metrics_are_left_alone():
    _, to_close = a.plan({"rentals_count": {"status": "served", "reason": ""}}, {"Agent refuses: other": 3})
    assert to_close == []  # a metric absent from the registry is not "served again": a human decides


class FakeGh:
    def __init__(self, open_issues=()):
        self.calls, self.open = [], list(open_issues)

    def __call__(self, cmd, **kw):
        self.calls.append(cmd[1:])
        a_ = cmd[1:]
        out = ""
        if a_[0] == "api" and "-X" not in a_ and "POST" not in a_ and "PATCH" not in a_:
            out = "\n".join(json.dumps(i) for i in self.open)
        return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")


def test_main_creates_the_issue_through_the_rest_api(tmp_path, monkeypatch):
    reg = tmp_path / "r.json"; reg.write_text(json.dumps(REG))
    fake = FakeGh(); monkeypatch.setattr(a.subprocess, "run", fake)
    assert a.main(str(reg), "https://example/run/1") == 0
    posts = [c for c in fake.calls if "POST" in c]
    assert len(posts) == 1 and any("Agent refuses: total_revenue_eur" in x for x in posts[0])
    assert any("agent-alert" in x for x in posts[0])
    body = next(x for x in posts[0] if x.startswith("body="))
    assert "480.0 vs expected 417.0" in body and "https://example/run/1" in body
    get = next(c for c in fake.calls if c[0] == "api" and "POST" not in c)
    assert "state=open" in get[1] and "labels=agent-alert" in get[1] and "--paginate" in get


def test_main_without_a_registry_does_nothing(tmp_path, monkeypatch):
    fake = FakeGh(); monkeypatch.setattr(a.subprocess, "run", fake)
    assert a.main(str(tmp_path / "missing.json"), "u") == 0 and fake.calls == []


def test_main_closes_a_resolved_alert(tmp_path, monkeypatch):
    reg = tmp_path / "r.json"; reg.write_text(json.dumps({"total_revenue_eur": {"status": "served", "reason": ""}}))
    fake = FakeGh([{"number": 5, "title": "Agent refuses: total_revenue_eur"}]); monkeypatch.setattr(a.subprocess, "run", fake)
    a.main(str(reg), "u")
    patch = next(c for c in fake.calls if "PATCH" in c)
    assert "repos/{owner}/{repo}/issues/5" in patch and "state=closed" in patch


def _wf():
    d = yaml.safe_load((ROOT / ".github/workflows/agent-gate.yml").read_text())
    d["on"] = d.get("on", d.get(True))
    return d


def test_alert_job_never_runs_on_pull_requests_and_is_the_only_one_with_issues_write():
    wf = _wf()
    job = wf["jobs"]["alert"]
    assert "pull_request" in job["if"] and "!=" in job["if"]
    assert job["permissions"]["issues"] == "write"
    assert wf["permissions"] == {"contents": "read"} and "permissions" not in wf["jobs"]["gate"]


def test_drill_input_seeds_a_drift_only_when_asked():
    wf = _wf()
    assert wf["on"]["workflow_dispatch"]["inputs"]["seed_drift"]["type"] == "boolean"
    steps = wf["jobs"]["gate"]["steps"]
    names = [s.get("name", "") for s in steps]
    drill = next(s for s in steps if s.get("name", "").startswith("Seed a drift"))
    assert "inputs.seed_drift" in drill["if"]
    assert names.index(drill["name"]) < names.index("Build warehouse (dbt seed + run)")


def test_main_does_not_open_a_duplicate_and_ignores_pull_requests_in_the_listing(tmp_path, monkeypatch):
    reg = tmp_path / "r.json"; reg.write_text(json.dumps(REG))
    fake = FakeGh([{"number": 9, "title": "Agent refuses: total_revenue_eur"}]); monkeypatch.setattr(a.subprocess, "run", fake)
    a.main(str(reg), "u")
    assert not any("POST" in c for c in fake.calls)
    fake2 = FakeGh([{"number": 9, "title": "Agent refuses: total_revenue_eur", "pull_request": {}}]); monkeypatch.setattr(a.subprocess, "run", fake2)
    a.main(str(reg), "u")
    assert any("POST" in c for c in fake2.calls)  # a PR with that title is not an alert
