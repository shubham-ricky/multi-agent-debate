"""Runs the debate: alternating debater turns, then a structured verdict from the judge."""

from __future__ import annotations

from typing import Any, Callable

from . import prompts
from .models import DebateConfig, DebateResult, Side, Turn, Verdict

# Server-side refusal fallback: if a safety classifier declines, the API reruns the
# request on a suitable fallback model inside the same call.
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class DebateError(RuntimeError):
    pass


def _text_of(response: Any) -> str:
    parts = [b.text for b in response.content if getattr(b, "type", None) == "text"]
    return "\n".join(parts).strip()


def debater_turn(client: Any, config: DebateConfig, side: Side, phase: str, turns: list[Turn]) -> str:
    model = config.pro_model if side == "pro" else config.con_model
    response = client.beta.messages.create(
        model=model,
        max_tokens=16000,
        system=prompts.debater_system(config, side),
        messages=[{"role": "user", "content": prompts.debater_user(config, side, phase, turns)}],
        output_config={"effort": config.effort},
        betas=[FALLBACK_BETA],
        fallbacks="default",
    )
    if response.stop_reason == "refusal":
        raise DebateError(f"The {side} debater declined to argue this motion.")
    text = _text_of(response)
    if not text:
        raise DebateError(f"The {side} debater returned no text (stop_reason={response.stop_reason}).")
    return text


def judge(client: Any, config: DebateConfig, turns: list[Turn], order: tuple[Side, Side]) -> Verdict:
    try:
        response = _judge_request(client, config, turns, order)
    except ValueError as e:  # pydantic/JSON error on cut-off or invalid output
        raise DebateError(f"Judge output did not match the verdict schema: {e}") from e
    if response.stop_reason != "end_turn" or response.parsed_output is None:
        raise DebateError(f"Judge gave no usable verdict (stop_reason={response.stop_reason}).")
    return response.parsed_output


def _judge_request(client: Any, config: DebateConfig, turns: list[Turn], order: tuple[Side, Side]) -> Any:
    # Structured output: parse() turns the Verdict model into a JSON schema and validates the reply.
    return client.beta.messages.parse(
        model=config.judge_model,
        max_tokens=16000,
        system=prompts.JUDGE_SYSTEM,
        messages=[{"role": "user", "content": prompts.judge_user(config, turns, order)}],
        output_config={"effort": config.judge_effort},
        output_format=Verdict,
        betas=[FALLBACK_BETA],
        fallbacks="default",
    )


def run_debate(
    client: Any,
    config: DebateConfig,
    on_turn: Callable[[Turn], None] | None = None,
) -> DebateResult:
    turns: list[Turn] = []
    for rnd, phase in enumerate(config.phases()):
        for side in ("pro", "con"):
            text = debater_turn(client, config, side, phase, turns)
            turn = Turn(
                side=side,
                phase=phase,
                round=rnd,
                text=text,
                model=config.pro_model if side == "pro" else config.con_model,
            )
            turns.append(turn)
            if on_turn:
                on_turn(turn)

    verdict = judge(client, config, turns, ("pro", "con"))
    swapped = judge(client, config, turns, ("con", "pro")) if config.swap_check else None
    return DebateResult(config=config, turns=turns, verdict=verdict, swapped_verdict=swapped)
