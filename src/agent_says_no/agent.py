"""Agent interface, a deterministic stub (Cortex adapter later), the CI eval and the serving wrapper."""
import json
from dataclasses import dataclass
from typing import Protocol
from .compare import within_tolerance
from .gate import _rows
from .registry import Registry


class Agent(Protocol):
    def answer(self, question: str) -> float | None: ...


class StubAgent:
    """Simulated agent: reads the warehouse metric behind the question. `bias` simulates a drifting agent/semantic view."""

    def __init__(self, db, bias: dict | None = None):
        self.q2m = {r["question"]: r["metric"] for r in _rows(db, "select question, metric from golden_questions")}
        self.values = {r["metric"]: r["actual_value"] for r in _rows(db, "select metric, actual_value from metrics")}
        self.bias = bias or {}

    def answer(self, question):
        m = self.q2m.get(question)
        if m is None:
            return None
        if m not in self.values:
            return None
        return self.values[m] * self.bias.get(m, 1.0)


def eval_agent(agent: Agent, golden: list[dict], reg: Registry, tries: int = 3) -> Registry:
    """Ask every golden question `tries` times; ALL answers must be within tolerance, else the metric is refused."""
    for g in golden:
        for _ in range(tries):
            got = agent.answer(g["question"])
            if not within_tolerance(g["expected_value"], got, g["tolerance"]):
                if reg.is_served(g["metric"]):  # already refused by the data check: one explanation is enough
                    reg.refuse(g["metric"], f"the assistant answered {got} but the business expects {g['expected_value']} (tolerance {g['tolerance']:.0%})")
                break
    return reg


@dataclass
class Reply:
    text: str
    value: float | None
    refused: bool


class ServingAgent:
    def __init__(self, inner: Agent, reg: Registry, golden: list[dict], flags_path, allowed=None):
        self.inner, self.reg, self.flags_path, self.allowed = inner, reg, flags_path, allowed
        self.q2m = {g["question"]: g["metric"] for g in golden}

    def ask(self, question: str) -> Reply:
        metric = self.q2m.get(question)
        if metric is None:
            why = "question not covered by a validated metric"
            self._flag(metric, question, why)
            return Reply(f"I won't answer: {why}. Flag recorded.", None, True)
        if self.allowed is not None and metric not in self.allowed:
            why = "metric not in the agent's instructions"
            self._flag(metric, question, why)
            return Reply(f"I won't answer on '{metric}': {why}. Flag recorded.", None, True)
        value = self.inner.answer(question) if self.reg.is_served(metric) else None
        if value is None:
            why = self.reg.reason(metric) if not self.reg.is_served(metric) else "agent returned no value"
            self._flag(metric, question, why)
            return Reply(
                f"I won't answer on '{metric}': {why}. I spotted a deviation, it may need correcting. Flag recorded for the data owner.",
                None, True)
        return Reply(f"{value}", value, False)

    def _flag(self, metric, question, why):
        with open(self.flags_path, "a") as f:
            f.write(json.dumps({"metric": metric, "question": question, "reason": why}) + "\n")
