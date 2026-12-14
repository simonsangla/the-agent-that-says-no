"""Generate the agent's semantic file and instructions from the business rules (dbt model agent_semantic)."""
import re
import sys
from pathlib import Path

import yaml

from .gate import _rows


def render(db) -> tuple[str, str]:
    rows = _rows(db, "select * from agent_semantic order by metric")
    metrics = [{"name": r["metric"], "question": r["question"], "description": r["description"], "owner": r["owner"],
                "unit": r["unit"], "expected_value": float(r["expected_value"]), "tolerance": float(r["tolerance"])}
               for r in rows]
    head = "# Generated from the dbt model agent_semantic. Do not edit by hand.\n"
    sem = head + yaml.safe_dump({"metrics": metrics}, sort_keys=False, allow_unicode=True)
    lines = ["<!-- Generated from the dbt model agent_semantic. Do not edit by hand. -->",
             "# Agent instructions", "",
             "You answer business questions about bike rentals, only on the metrics below.", "",
             "## Allowed metrics"]
    lines += [f"- `{m['name']}`: {m['description']} ({m['unit']}), owner {m['owner']}" for m in metrics]
    lines += ["", "## Rules",
              "- Answer only a question that maps to an allowed metric, with the number and nothing else.",
              "- Refuse any other question and say it is not covered.",
              "- Refuse a metric when the checks flag a deviation from the expected result, say why, and record a flag for the data owner.", ""]
    return sem, "\n".join(lines)


def allowed_metrics(instructions: str) -> set[str]:
    return set(re.findall(r"^- `([A-Za-z0-9_]+)`:", instructions, flags=re.M))


if __name__ == "__main__":
    sem, instr = render(sys.argv[1])
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    (out / "semantic_model.yaml").write_text(sem)
    (out / "agent_instructions.md").write_text(instr)
