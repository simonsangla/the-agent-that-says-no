"""CI entrypoint: `python -m agent_says_no.cli DB REGISTRY [--agent-bias metric=factor]`.
Exit 1 when any metric is refused (the pipeline shows red), registry.json is always written."""
import sys
from .agent import StubAgent, eval_agent
from .gate import evaluate_warehouse, load_golden


def main(argv):
    db, out = argv[0], argv[1]
    bias = {k: float(v) for k, v in (a.split("=") for a in argv[2:])}
    reg = evaluate_warehouse(db)
    if not reg.metrics():
        print("no golden metric evaluated: refusing everything (fail closed)")
        return 2
    eval_agent(StubAgent(db, bias=bias), load_golden(db), reg, tries=3)
    reg.save(out)
    refused = [m for m in reg.metrics() if not reg.is_served(m)]
    for m in reg.metrics():
        print(f"{m}: {'SERVED' if reg.is_served(m) else 'REFUSED - ' + reg.reason(m)}")
    return 1 if refused else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
