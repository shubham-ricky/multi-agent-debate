"""Command line entry point: python -m debate "Your motion here" """

from __future__ import annotations

import argparse
import sys
import textwrap
from pathlib import Path

from .engine import DebateError, run_debate
from .models import DEFAULT_MODEL, DebateConfig, Turn
from .prompts import SIDE_LABEL
from .render import to_json, to_markdown

EFFORTS = ["low", "medium", "high", "xhigh", "max"]


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m debate",
        description="Two Claude agents debate a motion and a third judges the winner.",
    )
    p.add_argument("motion", help='The motion, e.g. "AI should be allowed to grade university exams"')
    p.add_argument("--rounds", type=int, default=1, help="Rebuttal rounds between opening and closing (default 1)")
    p.add_argument("--model", default=DEFAULT_MODEL, help="Model for all three agents")
    p.add_argument("--pro-model", help="Override the model for the proposition")
    p.add_argument("--con-model", help="Override the model for the opposition")
    p.add_argument("--judge-model", help="Override the model for the judge")
    p.add_argument("--effort", choices=EFFORTS, default="medium", help="Debater effort (default medium)")
    p.add_argument("--judge-effort", choices=EFFORTS, default="high", help="Judge effort (default high)")
    p.add_argument("--max-words", type=int, default=250, help="Word limit per speech (default 250)")
    p.add_argument("--pro-persona", default="", help='Style for the proposition, e.g. "a cautious economist"')
    p.add_argument("--con-persona", default="", help="Style for the opposition")
    p.add_argument("--swap-check", action="store_true", help="Judge twice with speaking order reversed to test position bias")
    p.add_argument("--out", type=Path, help="Write the transcript to a .md or .json file")
    p.add_argument("--dry-run", action="store_true", help="Run offline with placeholder speeches (no API key needed)")
    return p


def _print_turn(turn: Turn) -> None:
    print(f"\n=== {turn.phase.upper()}: {SIDE_LABEL[turn.side]} ===")
    print(textwrap.fill(turn.text, width=100, replace_whitespace=False))
    sys.stdout.flush()


def main(argv: list[str] | None = None, client=None) -> int:
    args = build_parser().parse_args(argv)
    if args.rounds < 0:
        print("--rounds must be 0 or more", file=sys.stderr)
        return 2

    config = DebateConfig(
        motion=args.motion,
        rebuttal_rounds=args.rounds,
        pro_model=args.pro_model or args.model,
        con_model=args.con_model or args.model,
        judge_model=args.judge_model or args.model,
        effort=args.effort,
        judge_effort=args.judge_effort,
        max_words=args.max_words,
        pro_persona=args.pro_persona,
        con_persona=args.con_persona,
        swap_check=args.swap_check,
    )

    if client is None:
        if args.dry_run:
            from .fake import FakeClient

            client = FakeClient()
        else:
            import anthropic

            client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY or an `ant auth login` profile

    print(f"Motion: {config.motion}")
    try:
        result = run_debate(client, config, on_turn=_print_turn)
    except DebateError as e:
        print(f"\nDebate stopped: {e}", file=sys.stderr)
        return 1

    v = result.verdict
    print(f"\n=== VERDICT: {v.winner.upper()} wins (pro {v.pro_scores.total}/40, con {v.con_scores.total}/40) ===")
    print(textwrap.fill(v.reasoning, width=100))
    if result.swapped_verdict is not None:
        s = result.swapped_verdict
        status = "consistent" if result.consistent else "INCONSISTENT"
        print(f"Position bias check: reversed order picked {s.winner.upper()} ({status})")

    if args.out:
        text = to_json(result) if args.out.suffix.lower() == ".json" else to_markdown(result)
        args.out.write_text(text, encoding="utf-8")
        print(f"\nSaved transcript to {args.out}")
    return 0
