from __future__ import annotations

import re
from abc import ABCMeta, abstractmethod
from re import Pattern

from .repr import repr_with_args
from .types import Spec


class ValueMatcher(metaclass=ABCMeta):
    @abstractmethod
    def __repr__(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def matches(self, other: str) -> bool:
        raise NotImplementedError

    @classmethod
    def from_spec(cls, spec: Spec) -> ValueMatcher:
        if "matches" in spec:
            return ExactValueMatcher(spec["matches"])
        if "matches_regex" in spec:
            return RegexValueMatcher(spec["matches_regex"])

        raise ValueError(f"Invalid matcher spec: {spec}")


class ExactValueMatcher(ValueMatcher):
    def __init__(self, value: str):
        self.value = value

    def __repr__(self) -> str:
        return repr_with_args(self, value=self.value)

    def __str__(self) -> str:
        return self.value

    def matches(self, other: str) -> bool:
        return self.value == other


class RegexValueMatcher(ValueMatcher):
    def __init__(self, pattern: str | Pattern[str]):
        self.pattern = re.compile(pattern)

    def __repr__(self) -> str:
        return repr_with_args(self, pattern=self.pattern)

    def __str__(self) -> str:
        return self.pattern.pattern

    def matches(self, other: str) -> bool:
        return bool(self.pattern.match(other))
