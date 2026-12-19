"""Arithmetic helpers for the Python toy sample."""

from __future__ import annotations


def add(left: float, right: float) -> float:
    """Return the sum of two numbers."""
    return left + right


def divide(numerator: float, denominator: float) -> float:
    """Divide *numerator* by *denominator*.

    Raises:
        ZeroDivisionError: If *denominator* is zero.
    """
    if denominator == 0:
        raise ZeroDivisionError("denominator must not be zero")
    return numerator / denominator


class Calculator:
    """Stateful calculator that tracks the last result."""

    def __init__(self, initial: float = 0.0) -> None:
        self._value = initial

    @property
    def value(self) -> float:
        """Current accumulator value."""
        return self._value

    def add(self, amount: float) -> float:
        """Add *amount* to the accumulator and return the new value."""
        self._value = add(self._value, amount)
        return self._value

    def reset(self) -> None:
        """Reset the accumulator to zero."""
        self._value = 0.0
