"""Data types shared by the debaters, the judge and the CLI."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, Field

DEFAULT_MODEL = "claude-opus-5-6"

Side = Literal["pro", "con"]
Phase = Literal["opening", "rebuttal", "closing"]


@dataclass
class DebateConfig:
    motion: str
    rebuttal_rounds: int = 1
    pro_model: str = DEFAULT_MODEL
    con_model: str = DEFAULT_MODEL
    judge_model: str = DEFAULT_MODEL
    effort: str = "medium"  # low | medium | high | xhigh | max
    judge_effort: str = "high"
    max_words: int = 250
    pro_persona: str = ""
    con_persona: str = ""
    swap_check: bool = False  # judge twice with the speaking order reversed

    def phases(self) -> list[Phase]:
        return ["opening"] + ["rebuttal"] * self.rebuttal_rounds + ["closing"]


@dataclass
class Turn:
    side: Side
    phase: Phase
    round: int
    text: str
    model: str = ""


class SideScore(BaseModel):
    argument_quality: int = Field(description="Strength and logic of the case, 1 to 10")
    evidence: int = Field(description="Use of examples, data and reasoning to back claims, 1 to 10")
    rebuttal: int = Field(description="How well it engaged with and answered the other side, 1 to 10")
    clarity: int = Field(description="Structure and clarity of expression, 1 to 10")

    @property
    def total(self) -> int:
        return self.argument_quality + self.evidence + self.rebuttal + self.clarity


class Verdict(BaseModel):
    winner: Literal["pro", "con", "tie"]
    pro_scores: SideScore
    con_scores: SideScore
    key_moments: list[str] = Field(description="Two to four moments that decided the debate")
    reasoning: str = Field(description="A short paragraph explaining the decision")


@dataclass
class DebateResult:
    config: DebateConfig
    turns: list[Turn]
    verdict: Verdict
    swapped_verdict: Verdict | None = None
    judge_order: list[Side] = field(default_factory=lambda: ["pro", "con"])

    @property
    def consistent(self) -> bool | None:
        """True when the swapped-order judge picked the same winner. None if not checked."""
        if self.swapped_verdict is None:
            return None
        return self.swapped_verdict.winner == self.verdict.winner
