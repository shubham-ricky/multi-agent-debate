import json

import pytest

from debate import DebateConfig, SideScore, Verdict, run_debate
from debate.cli import main
from debate.engine import FALLBACK_BETA, DebateError
from debate.fake import FakeClient
from debate.prompts import format_transcript
from debate.render import to_json, to_markdown


def verdict(winner, pro=(7, 7, 7, 7), con=(6, 6, 6, 6)):
    return Verdict(
        winner=winner,
        pro_scores=SideScore(**dict(zip(["argument_quality", "evidence", "rebuttal", "clarity"], pro))),
        con_scores=SideScore(**dict(zip(["argument_quality", "evidence", "rebuttal", "clarity"], con))),
        key_moments=["a", "b"],
        reasoning="because",
    )


def debater_requests(client):
    return [r for r in client.requests if "output_format" not in r]


def judge_requests(client):
    return [r for r in client.requests if "output_format" in r]


def test_turn_order_and_count():
    client = FakeClient()
    result = run_debate(client, DebateConfig(motion="Homework should be banned", rebuttal_rounds=2))
    # opening + 2 rebuttals + closing, two speakers each
    assert [(t.phase, t.side) for t in result.turns] == [
        ("opening", "pro"), ("opening", "con"),
        ("rebuttal", "pro"), ("rebuttal", "con"),
        ("rebuttal", "pro"), ("rebuttal", "con"),
        ("closing", "pro"), ("closing", "con"),
    ]
    assert len(debater_requests(client)) == 8
    assert len(judge_requests(client)) == 1


def test_zero_rebuttal_rounds():
    result = run_debate(FakeClient(), DebateConfig(motion="m", rebuttal_rounds=0))
    assert [t.phase for t in result.turns] == ["opening", "opening", "closing", "closing"]


def test_each_debater_sees_the_transcript_so_far():
    client = FakeClient()
    result = run_debate(client, DebateConfig(motion="m"))
    reqs = debater_requests(client)
    assert "(No speeches yet.)" in reqs[0]["messages"][0]["content"]
    # The con opening sees the pro opening, the last speech sees everything before it
    assert result.turns[0].text in reqs[1]["messages"][0]["content"]
    for earlier in result.turns[:-1]:
        assert earlier.text in reqs[-1]["messages"][0]["content"]


def test_debaters_get_their_own_side_and_persona():
    client = FakeClient()
    run_debate(client, DebateConfig(motion="m", pro_persona="a poet", con_persona="an engineer"))
    pro, con = debater_requests(client)[:2]
    assert "PROPOSITION" in pro["system"] and "a poet" in pro["system"]
    assert "OPPOSITION" in con["system"] and "an engineer" in con["system"]
    assert "a poet" not in con["system"]


def test_request_shape():
    client = FakeClient()
    cfg = DebateConfig(motion="m", pro_model="claude-opus-5-6", con_model="claude-sonnet-5-6",
                       judge_model="claude-opus-5-6", effort="low", judge_effort="high")
    run_debate(client, cfg)
    pro, con = debater_requests(client)[:2]
    assert pro["model"] == "claude-opus-5-6" and con["model"] == "claude-sonnet-5-6"
    assert pro["output_config"] == {"effort": "low"}
    j = judge_requests(client)[0]
    assert j["output_format"] is Verdict and j["output_config"] == {"effort": "high"}
    for r in client.requests:
        assert r["betas"] == [FALLBACK_BETA] and r["fallbacks"] == "default"
        # Opus 5.6 rejects sampling params and disabled thinking
        assert not {"temperature", "top_p", "top_k", "thinking"} & r.keys()


def test_swap_check_reverses_order_and_flags_inconsistency():
    client = FakeClient(verdicts=[verdict("pro"), verdict("con", pro=(5,) * 4, con=(8,) * 4)])
    result = run_debate(client, DebateConfig(motion="m", swap_check=True))
    first, second = judge_requests(client)
    t1, t2 = first["messages"][0]["content"], second["messages"][0]["content"]
    assert t1.index("[OPENING, PROPOSITION") < t1.index("[OPENING, OPPOSITION")
    assert t2.index("[OPENING, OPPOSITION") < t2.index("[OPENING, PROPOSITION")
    assert result.consistent is False


def test_consistency_none_without_swap():
    result = run_debate(FakeClient(), DebateConfig(motion="m"))
    assert result.consistent is None


def test_format_transcript_keeps_rounds_in_order():
    from debate.models import Turn
    turns = [Turn("pro", "opening", 0, "P0"), Turn("con", "opening", 0, "C0"),
             Turn("pro", "closing", 1, "P1"), Turn("con", "closing", 1, "C1")]
    out = format_transcript(turns, ("con", "pro"))
    assert out.index("C0") < out.index("P0") < out.index("C1") < out.index("P1")


def test_scores_total():
    assert verdict("pro").pro_scores.total == 28


def test_refusal_stops_the_debate():
    client = FakeClient()
    from types import SimpleNamespace
    client.beta.messages.create = lambda **kw: SimpleNamespace(content=[], stop_reason="refusal")
    with pytest.raises(DebateError, match="declined"):
        run_debate(client, DebateConfig(motion="m"))


def test_bad_judge_output_raises():
    client = FakeClient()
    from types import SimpleNamespace
    client.beta.messages.parse = lambda **kw: SimpleNamespace(parsed_output=None, stop_reason="max_tokens")
    with pytest.raises(DebateError, match="verdict"):
        run_debate(client, DebateConfig(motion="m"))


def test_markdown_and_json_render():
    result = run_debate(FakeClient(verdicts=[verdict("pro"), verdict("pro")]),
                        DebateConfig(motion="Cats beat dogs", swap_check=True))
    md = to_markdown(result)
    assert md.startswith("# Debate: Cats beat dogs")
    assert "**Winner: PRO**" in md and "| **Total** | **28** | **24** |" in md
    assert "Consistent with the first verdict." in md
    data = json.loads(to_json(result))
    assert data["verdict"]["winner"] == "pro" and len(data["turns"]) == 6 and data["consistent"] is True


def test_cli_dry_run_writes_files(tmp_path, capsys):
    md, js = tmp_path / "t.md", tmp_path / "t.json"
    assert main(["Exams should be open book", "--dry-run", "--rounds", "0", "--out", str(md)]) == 0
    assert main(["Exams should be open book", "--dry-run", "--swap-check", "--out", str(js)]) == 0
    assert md.read_text().startswith("# Debate: Exams should be open book")
    assert json.loads(js.read_text())["consistent"] is True
    assert "VERDICT: PRO" in capsys.readouterr().out


def test_cli_rejects_negative_rounds(capsys):
    assert main(["m", "--dry-run", "--rounds", "-1"]) == 2


def test_schema_error_becomes_debate_error():
    client = FakeClient()

    def boom(**kw):
        raise ValueError("invalid json")

    client.beta.messages.parse = boom
    with pytest.raises(DebateError, match="schema"):
        run_debate(client, DebateConfig(motion="m"))
