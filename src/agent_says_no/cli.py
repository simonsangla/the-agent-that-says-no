"""CI entrypoint: `python -m agent_says_no.cli DB REGISTRY [--instructions FILE] [metric=factor ...]`.
The agent only serves the metrics listed in its generated instructions (default agent/agent_instructions.md);
a missing file serves nothing (fail closed).
Exit 1 when any metric is refused (the pipeline shows red), registry.json is always written."""
import sys
from pathlib import Path
from .agent import StubAgent, eval_agent
from .semantic import allowed_metrics
from .gate import evaluate_warehouse, load_golden


DEFAULT_INSTRUCTIONS = Path(__file__).resolve().parents[2] / "agent" / "agent_instructions.md"


def main(argv):
    db, out = argv[0], argv[1]
    rest, instr_path = argv[2:], DEFAULT_INSTRUCTIONS
    if "--instructions" in rest:
        i = rest.index("--instructions")
        instr_path, rest = Path(rest[i + 1]), rest[:i] + rest[i + 2:]
    bias = {k: float(v) for k, v in (a.split("=") for a in rest)}
    reg = evaluate_warehouse(db)
    if not reg.metrics():
        print("no golden metric evaluated: refusing everything (fail closed)")
        return 2
    eval_agent(StubAgent(db, bias=bias), load_golden(db), reg, tries=3)
    allowed = allowed_metrics(instr_path.read_text()) if instr_path.exists() else set()
    for m in reg.metrics():
        if m not in allowed:
            why = "metric not in the agent's instructions" if instr_path.exists() else "agent instructions file missing"
            reg.refuse(m, why)
    reg.save(out)
    refused = [m for m in reg.metrics() if not reg.is_served(m)]
    for m in reg.metrics():
        print(f"{m}: {'SERVED' if reg.is_served(m) else 'REFUSED - ' + reg.reason(m)}")
    return 1 if refused else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
