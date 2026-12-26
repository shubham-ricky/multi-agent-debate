"""All prompt text lives here so students can read and change it in one place."""

from __future__ import annotations

from .models import DebateConfig, Phase, Side, Turn

SIDE_LABEL = {"pro": "PROPOSITION (for the motion)", "con": "OPPOSITION (against the motion)"}

PHASE_GUIDE = {
    "opening": "Give your opening statement. Set out your two or three strongest arguments.",
    "rebuttal": "Give a rebuttal. Answer the other side's latest points directly, then reinforce your case.",
    "closing": "Give your closing statement. Summarise why your side has won the debate. Add no new arguments.",
}


def debater_system(config: DebateConfig, side: Side) -> str:
    persona = config.pro_persona if side == "pro" else config.con_persona
    lines = [
        "You are a skilled competitive debater taking part in a formal, structured debate.",
        f"You speak for the {SIDE_LABEL[side]}. Argue your side as persuasively as you honestly can,",
        "even if you would personally take the other view. Stay civil and stick to the motion.",
        "Do not invent statistics or sources. If you use a figure, say how confident you are in it.",
        f"Keep each speech under {config.max_words} words. Write plain prose, no headings.",
    ]
    if persona:
        lines.append(f"Debating style: {persona}")
    return "\n".join(lines)


def format_transcript(turns: list[Turn], order: tuple[Side, Side] = ("pro", "con")) -> str:
    if not turns:
        return "(No speeches yet.)"
    rank = {side: i for i, side in enumerate(order)}
    ordered = sorted(turns, key=lambda t: (t.round, rank[t.side]))
    return "\n\n".join(
        f"[{t.phase.upper()}, {SIDE_LABEL[t.side]}]\n{t.text.strip()}" for t in ordered
    )


def debater_user(config: DebateConfig, side: Side, phase: Phase, turns: list[Turn]) -> str:
    return (
        f"Motion: {config.motion}\n\n"
        f"Transcript so far:\n{format_transcript(turns)}\n\n"
        f"You are the {SIDE_LABEL[side]}. {PHASE_GUIDE[phase]}"
    )


JUDGE_SYSTEM = (
    "You are an experienced, impartial debate adjudicator. Judge only what was said in the "
    "transcript, not your own opinion of the motion. Reward clear reasoning, honest use of "
    "evidence and direct engagement with the other side. Penalise invented facts, evasion and "
    "repetition. Score each side from 1 to 10 on every criterion. Speaking order is not a "
    "factor. Declare a tie only if the sides are genuinely level."
)


def judge_user(config: DebateConfig, turns: list[Turn], order: tuple[Side, Side]) -> str:
    return (
        f"Motion: {config.motion}\n\n"
        f"Full transcript:\n{format_transcript(turns, order)}\n\n"
        "Score both sides and decide the winner."
    )
