import json
import subprocess
from scripts import automerge_decide as m


class FakeGh:
    """Records gh calls; answers pr view / api files / pr merge / workflow run."""
    def __init__(self, files, head="abc", labels=(), draft=False, base="main"):
        self.calls, self.files, self.head, self.labels, self.draft, self.base = [], files, head, labels, draft, base

    def __call__(self, cmd, **kw):
        self.calls.append(cmd[1:])
        a = cmd[1:]
        out = ""
        if a[:2] == ["pr", "view"]:
            out = json.dumps({"isDraft": self.draft, "labels": [{"name": l} for l in self.labels],
                              "headRefOid": self.head, "state": "OPEN", "baseRefName": self.base})
        elif a[0] == "api":
            out = "\n".join(json.dumps(f) for f in self.files)
        return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")

    def ran(self, *prefix):
        return any(c[:len(prefix)] == list(prefix) for c in self.calls)


DOC = [{"filename": "docs/a.md", "status": "added"}]


def test_eligible_pr_is_merged_pinned_to_ci_head_then_gate_is_relaunched_on_main(monkeypatch):
    fake = FakeGh(DOC); monkeypatch.setattr(m.subprocess, "run", fake)
    m.main("7", "abc")
    assert fake.ran("pr", "merge", "7", "--merge", "--match-head-commit", "abc")
    assert fake.ran("workflow", "run", "agent-gate.yml", "--ref", "main")


def test_manual_pr_is_not_merged_and_gate_not_relaunched(monkeypatch):
    fake = FakeGh([{"filename": "src/x.py", "status": "modified"}]); monkeypatch.setattr(m.subprocess, "run", fake)
    m.main("7", "abc")
    assert not fake.ran("pr", "merge") and not fake.ran("workflow", "run")


def test_moved_head_is_not_merged(monkeypatch):
    fake = FakeGh(DOC, head="zzz"); monkeypatch.setattr(m.subprocess, "run", fake)
    m.main("7", "abc")
    assert not fake.ran("pr", "merge")


def test_wrong_base_is_not_merged(monkeypatch):
    fake = FakeGh(DOC, base="dev"); monkeypatch.setattr(m.subprocess, "run", fake)
    m.main("7", "abc")
    assert not fake.ran("pr", "merge")
