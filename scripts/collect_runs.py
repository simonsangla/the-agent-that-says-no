"""Record what the real pipeline did on one built database: figures, the agent's replies to every business question, flags."""
import json
import sys
from pathlib import Path

from agent_says_no.agent import ServingAgent, StubAgent
from agent_says_no.cli import DEFAULT_INSTRUCTIONS
from agent_says_no.gate import _rows, load_golden
from agent_says_no.registry import Registry
from agent_says_no.semantic import allowed_metrics


def collect(db, registry_path, flags_path) -> dict:
    flags_path = Path(flags_path)
    flags_path.unlink(missing_ok=True)
    golden = load_golden(db)
    reg = Registry.load_or_closed(registry_path)
    allowed = allowed_metrics(DEFAULT_INSTRUCTIONS.read_text()) if DEFAULT_INSTRUCTIONS.exists() else set()
    agent = ServingAgent(StubAgent(db), reg, golden, flags_path, allowed=allowed)
    replies = {g["question"]: agent.ask(g["question"]).__dict__ for g in golden}
    figures = {r["metric"]: r["actual_value"] for r in _rows(db, "select metric, actual_value from metrics")}
    flags = [json.loads(l) for l in flags_path.read_text().splitlines()] if flags_path.exists() else []
    registry = json.loads(Path(registry_path).read_text())
    return {"figures": figures, "replies": replies, "flags": flags, "registry": registry}


if __name__ == "__main__":
    db, reg, flags, out = sys.argv[1:5]
    Path(out).write_text(json.dumps(collect(db, reg, flags), indent=1))
