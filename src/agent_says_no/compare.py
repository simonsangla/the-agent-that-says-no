"""Numeric comparison: tolerance only, never an LLM judge."""


def within_tolerance(expected: float, actual: float | None, tol: float) -> bool:
    """Relative tolerance; absolute when the expected value is 0."""
    if actual is None:
        return False
    if expected == 0:
        return abs(actual) <= tol
    return abs(actual - expected) <= abs(expected) * tol
