"""Turn a DebateResult into Markdown or JSON."""

from __future__ import annotations

import json
from dataclasses import asdict

from .models import DebateResult, SideScore, Verdict
from .prompts import SIDE_LABEL

CRITERIA = ["argument_quality", "evidence", "rebuttal", "clarity"]


def _score_table(v: Verdict) -> str:
    rows = ["| Criterion | Pro | Con |", "|---|---|---|"]
    for c in CRITERIA:
        rows.append(f"| {c.replace('_', ' ').title()} | {getattr(v.pro_scores, c)} | {getattr(v.con_scores, c)} |")
    rows.append(f"| **Total** | **{v.pro_scores.total}** | **{v.con_scores.total}** |")
    return "\n".join(rows)


def to_markdown(result: DebateResult) -> str:
    c, v = result.config, result.verdict
    out = [f"# Debate: {c.motion}", ""]
    out.append(f"Models: pro `{c.pro_model}`, con `{c.con_model}`, judge `{c.judge_model}`. Effort: {c.effort}.")
    out.append("")
    for t in result.turns:
        out.append(f"## {t.phase.title()}: {SIDE_LABEL[t.side]}")
        out.append("")
        out.append(t.text.strip())
        out.append("")
    out.append("## Verdict")
    out.append("")
    out.append(f"**Winner: {v.winner.upper()}**")
    out.append("")
    out.append(_score_table(v))
    out.append("")
    out.append("Key moments:")
    out.extend(f"- {m}" for m in v.key_moments)
    out.append("")
    out.append(v.reasoning.strip())
    if result.swapped_verdict is not None:
        s = result.swapped_verdict
        out.append("")
        out.append("## Position bias check")
        out.append("")
        out.append(
            f"With the speaking order reversed, the judge picked **{s.winner.upper()}** "
            f"(pro {s.pro_scores.total}, con {s.con_scores.total}). "
            + ("Consistent with the first verdict." if result.consistent else "This differs from the first verdict.")
        )
    return "\n".join(out) + "\n"


def to_json(result: DebateResult) -> str:
    data = {
        "config": asdict(result.config),
        "turns": [asdict(t) for t in result.turns],
        "verdict": result.verdict.model_dump(),
        "swapped_verdict": result.swapped_verdict.model_dump() if result.swapped_verdict else None,
        "consistent": result.consistent,
    }
    return json.dumps(data, indent=2, ensure_ascii=False)
