# Multi Agent Debate

Two Claude agents argue a motion in a structured debate, and a third Claude agent judges the winner with a scored, structured verdict.

```
Motion ──► PRO opening ──► CON opening ──► PRO rebuttal ──► CON rebuttal ──► PRO closing ──► CON closing
                                                                                                │
                                                     JUDGE (structured output: scores + winner) ◄┘
```

It is a small, readable example of a **multi agent workflow on the Claude Messages API**: role prompting, shared context passed between agents, structured outputs with Pydantic, and a simple test for **LLM judge position bias**.

## Setup

Requires Python 3.10 or newer.

```bash
git clone <this repo>
cd multi-agent-debate
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Credentials:

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

Try it offline first (no key needed, placeholder speeches):

```bash
python -m debate "Homework should be banned" --dry-run
```

## Usage

```bash
python -m debate "AI should be allowed to grade university exams"
python -m debate "Open source AI models do more good than harm" --rounds 2 --out transcript.md
python -m debate "LLMs understand language" --swap-check --out result.json
```

| Option | What it does |
|---|---|
| `--rounds N` | Rebuttal rounds between opening and closing (default 1, use 0 for opening and closing only) |
| `--model` | Model for all three agents (default `claude-opus-5-6`) |
| `--pro-model`, `--con-model`, `--judge-model` | Give each agent a different model |
| `--effort` | Debater effort: `low`, `medium` (default), `high`, `xhigh`, `max` |
| `--judge-effort` | Judge effort (default `high`) |
| `--max-words` | Word limit per speech (default 250) |
| `--pro-persona`, `--con-persona` | Debating style, e.g. `"a cautious economist"` |
| `--swap-check` | Judge a second time with the speaking order reversed and report whether the verdict holds |
| `--out FILE` | Save the transcript and verdict as `.md` or `.json` |
| `--dry-run` | Run offline with a fake client |

Sample motions are in `examples/motions.txt`.

## How it works

| File | Role |
|---|---|
| `debate/prompts.py` | Every prompt in one place: debater system prompt, phase instructions, judge rubric |
| `debate/engine.py` | The orchestration loop. Each speech is one API call that sees the motion and the transcript so far |
| `debate/models.py` | `DebateConfig`, `Turn`, and the Pydantic `Verdict` schema the judge must fill in |
| `debate/render.py` | Markdown and JSON output |
| `debate/fake.py` | Offline client that records every request, used by `--dry-run` and the tests |
| `debate/cli.py` | Command line interface |

Points worth noticing in the code:

- **The orchestrator is plain Python.** The agents never call each other. Your code decides who speaks next and what context they get. This is a workflow, not an autonomous agent, and that is usually the right choice when the steps are known.
- **Context is passed explicitly.** Each debater gets a fresh request containing the full transcript, so neither agent has hidden memory.
- **The judge uses structured outputs.** `client.beta.messages.parse(output_format=Verdict)` turns the Pydantic model into a JSON schema, so the verdict always comes back as scores per criterion, a winner, key moments and reasoning. Code checks `stop_reason` before trusting it.
- **Refusal fallbacks are on.** Requests send `fallbacks="default"` with the `server-side-fallback-2026-07-01` beta, so if a safety classifier declines a request the API reruns it on a fallback model inside the same call. Remove both arguments in `engine.py` if you do not want this.
- **Effort, not temperature.** Current models take `output_config.effort` to trade depth for cost and speed. Sampling parameters such as `temperature` are not accepted.
- **Data retention.** Claude Opus 5.6 needs 30 day data retention. If your organisation uses zero data retention, pass `--model claude-opus-5-5`.

A default run (one rebuttal round, no swap check) makes 7 API calls: 6 speeches and 1 verdict.

## Tests

```bash
pytest
```

The tests run offline against the fake client. They check turn order, that each debater sees the transcript so far, side and persona prompts, the exact request shape, the swap check, refusal and schema error handling, rendering, and the CLI.

## Classroom exercises

1. **Read the prompts.** Open `debate/prompts.py`. Predict how the debate changes if you delete the line "Do not invent statistics or sources". Run the same motion before and after and compare.
2. **Position bias.** Run five motions with `--swap-check`. How often does the judge change its mind when only the speaking order changes? What does that tell you about using an LLM as a judge?
3. **Model matchups.** Pit `--pro-model claude-opus-5-6` against `--con-model claude-sonnet-5-6` and swap sides on the same motion. Does the stronger model win from both sides? Does the judge favour its own model?
4. **Effort.** Run the same debate at `--effort low` and `--effort high`. Compare speech quality, the judge's scores and the token usage in the Console.
5. **Personas.** Give one side `--pro-persona "uses vivid stories, few numbers"` and the other `--con-persona "precise, data driven"`. Which style does the judge reward, and is that what the rubric asks for?
6. **Change the rubric.** Add a fifth criterion such as `honesty` to `SideScore` in `models.py` and to the judge prompt. Update the tests. What else in the code has to change?
7. **Panel of judges.** Extend `run_debate` to call three judges and take a majority vote. When do they disagree?
8. **Fact checker agent.** Add a fourth agent that reads each speech and flags claims that need a source before the next speaker replies. Where in the loop does it go, and how do you pass its notes on?
9. **Self critique.** Before each closing speech, let the debater see the judge's rubric. Does knowing the rubric game the score?

## Cost note

Each speech and verdict is a billed API call. Use `--dry-run` while exploring the code, and `--effort low` with `--rounds 0` for cheap live runs in class.
