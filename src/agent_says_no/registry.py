"""Per-metric state: served or refused, with the reason. Unknown = refused (fail closed)."""
import json
from pathlib import Path


class Registry:
    def __init__(self, state: dict):
        self._state = state

    def serve(self, metric: str) -> None:
        self._state[metric] = {"status": "served", "reason": ""}

    def refuse(self, metric: str, reason: str) -> None:
        self._state[metric] = {"status": "refused", "reason": reason}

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
