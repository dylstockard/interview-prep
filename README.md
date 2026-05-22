# interview-prep

An agentic approach to crafting solid interview answers.

Two Claude agents run a realistic mock interview as a team that critiques each other:

- an **interviewer** that generates real, web-grounded questions for your target role,
  drives natural follow-ups, and scores your performance; and
- a **defendant** that answers *as you* (grounded in a profile it builds from your
  background), then steps out of character to debrief you — flagging anything it may have
  overstated, what you undersold, stronger answers to consider, and gaps to fill.

Memory persists across rounds, so each round builds on the last until you stop.

## How a session works

1. **Intake** — the defendant reads your background files and asks clarifying questions to
   build a grounded profile (round 1 only; reused afterward).
2. **Questions** — the interviewer web-searches real questions for the role/company and
   produces a mixed technical + behavioral set (talk-only — no live coding).
3. **Interview** — the two agents go back and forth, with capped follow-ups.
4. **Feedback** — the interviewer scores you (technical, behavioral, communication,
   role-fit, overall) and notes what landed and what didn't.
5. **Debrief** — the defendant turns that into a coach-voice summary and asks you for
   anything needed to fill gaps.
6. **Memory + repeat** — lessons persist; on your confirmation it runs another round.

Everything is written to `data/sessions/<slug>/` (config, profile, cumulative
`learnings.json`, and per-round `questions/transcript/feedback/summary`).

## Requirements

- Python ≥ 3.11 and [`uv`](https://docs.astral.sh/uv/).
- The Claude Agent SDK shells out to the **Claude Code CLI** (Node.js), so that must be
  installed and on your `PATH` for real runs.
- An `ANTHROPIC_API_KEY` for real agent calls. (Use `--mock` to try the flow without one.)
  Set it in your shell, or put it in a `.env` file in the project root — it's loaded
  automatically on startup:

  ```bash
  echo 'ANTHROPIC_API_KEY=sk-ant-...' > .env   # .env is gitignored
  ```

## Install

```bash
uv sync --extra dev
```

## Usage

```bash
# Real interview (requires ANTHROPIC_API_KEY + Claude Code CLI):
export ANTHROPIC_API_KEY=sk-ant-...
uv run python -m interview_prep \
  --role "Senior Backend Engineer" \
  --company "Acme" \
  --jd-file ./job.txt \
  -f ./resume.pdf -f ./portfolio.md

# Resume an existing session (reuses the saved profile):
uv run python -m interview_prep --resume senior-backend-engineer-20260101-120000
```

Useful flags: `--questions N`, `--followups N`, `--interviewer-model`,
`--defendant-model`, `--data-dir`.

### Try it without an API key

```bash
# Scripted LLM backend + scripted input — runs the whole pipeline offline:
uv run python -m interview_prep --mock --auto --role "Backend Engineer" --rounds 2
```

## Development

```bash
uv run pytest          # unit + orchestration tests (all run offline via the mock backend)
```

The orchestration core is decoupled from both the LLM (`llm.py`: real SDK vs mock backend)
and the UI (`ui.py`: console vs scripted IO), so the full flow is testable without network
or an API key, and a web frontend can be added later without reworking the core.
