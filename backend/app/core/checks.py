"""Do records agree with each other? One question, and what is wrong."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Check:
    """One question, how many records it looked at, and what is wrong."""

    name: str
    compared: int = 0
    problems: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems

    def expect(self, condition: bool, problem: str) -> None:
        self.compared += 1
        if not condition:
            self.problems.append(problem)
