import pytest
from agent_says_no.compare import within_tolerance


def test_exact_value_passes():
    assert within_tolerance(100.0, 100.0, 0.01)


def test_inside_relative_tolerance_passes():
    assert within_tolerance(100.0, 100.9, 0.01)


def test_outside_relative_tolerance_fails():
    assert not within_tolerance(100.0, 102.0, 0.01)


def test_zero_expected_uses_absolute_tolerance():
    assert within_tolerance(0.0, 0.005, 0.01)
    assert not within_tolerance(0.0, 0.5, 0.01)


def test_none_actual_fails():
    assert not within_tolerance(10.0, None, 0.01)
