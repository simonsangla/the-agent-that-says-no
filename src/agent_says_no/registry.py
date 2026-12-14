"""Per-metric state: served or refused, with the reason. Unknown = refused (fail closed)."""
import json
from pathlib import Path

from .compare import within_tolerance


class Registry:
    def __init__(self, state: dict):
        self._state = state

    def serve(self, metric: str) -> None:
        if self._state.get(metric, {}).get("status") == "refused":
            return  # a refusal is sticky: only a fresh registry can serve again
        self._state[metric] = {"status": "served", "reason": ""}

    def refuse(self, metric: str, reason: str) -> None:
        old = self._state.get(metric, {})
        if old.get("status") == "refused" and old["reason"]:
            reason = f"{old['reason']}; {reason}"
        self._state[metric] = {"status": "refused", "reason": reason}

    def lift(self, metric: str, signed_by: str, validated_value: float, warehouse_value: float, tolerance: float) -> None:
        """Only a named business signer, validating the value the warehouse actually holds, lifts a refusal."""
        if not signed_by or not signed_by.strip():
            raise ValueError("a refusal is lifted only by a named business signer")
        if not within_tolerance(validated_value, warehouse_value, tolerance):
            raise ValueError(f"the signed value {validated_value} does not match the warehouse {warehouse_value}")
        self._state[metric] = {"status": "served", "reason": ""}

    def is_served(self, metric: str) -> bool:
        return self._state.get(metric, {}).get("status") == "served"

    def reason(self, metric: str) -> str:
        return self._state.get(metric, {}).get("reason", "metric not validated")

    def metrics(self) -> list[str]:
        return sorted(self._state)

    def save(self, path) -> None:
        Path(path).write_text(json.dumps(self._state, indent=2, sort_keys=True))

    @classmethod
    def load(cls, path) -> "Registry":
        return cls(json.loads(Path(path).read_text()))

    @classmethod
    def load_or_closed(cls, path) -> "Registry":
        """Serving entrypoint: a missing or unreadable registry serves nothing."""
        try:
            return cls.load(path)
        except (OSError, ValueError):
            return cls({})
