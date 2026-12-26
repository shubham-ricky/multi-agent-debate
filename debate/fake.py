"""An offline stand-in for anthropic.Anthropic, used by --dry-run and the tests.

It records every request so you can inspect exactly what would be sent to the API.
"""

from __future__ import annotations

import json
import re
from types import SimpleNamespace
from typing import Any

from .models import SideScore, Verdict


def _block(text: str) -> SimpleNamespace:
    return SimpleNamespace(type="text", text=text)


class _FakeMessages:
    def __init__(self, owner: "FakeClient"):
        self._owner = owner

    def create(self, **kwargs: Any) -> SimpleNamespace:
        self._owner.requests.append(kwargs)
        user = kwargs["messages"][-1]["content"]
        side = "pro" if "PROPOSITION" in user.split("You are the")[-1] else "con"
        phase = re.findall(r"Give (?:your |a )?(\w+)", user)[-1]
        n = sum(1 for r in self._owner.requests if "output_format" not in r)
        text = (
            f"[dry run] {side.upper()} {phase} speech #{n}. "
            f"A real run would put a {side} argument on the motion here."
        )
        return SimpleNamespace(content=[_block(text)], stop_reason="end_turn", model=kwargs["model"])

    def parse(self, **kwargs: Any) -> SimpleNamespace:
        self._owner.requests.append(kwargs)
        verdict = self._owner.verdicts.pop(0) if self._owner.verdicts else Verdict(
            winner="pro",
            pro_scores=SideScore(argument_quality=7, evidence=6, rebuttal=7, clarity=8),
            con_scores=SideScore(argument_quality=6, evidence=6, rebuttal=6, clarity=7),
            key_moments=["[dry run] Pro's opening framed the motion.", "[dry run] Con's rebuttal missed a point."],
            reasoning="[dry run] Placeholder verdict. A real judge explains its decision here.",
        )
        return SimpleNamespace(
            content=[_block(json.dumps(verdict.model_dump()))],
            parsed_output=verdict,
            stop_reason="end_turn",
            model=kwargs["model"],
        )


class FakeClient:
    def __init__(self, verdicts: list[Verdict] | None = None):
        self.requests: list[dict[str, Any]] = []
        self.verdicts = list(verdicts or [])
        self.beta = SimpleNamespace(messages=_FakeMessages(self))
