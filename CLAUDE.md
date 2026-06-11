# Outbound Campaign Crew

CrewAI agent that turns an [account-research-agent](https://github.com/aehirota/account-research-agent) `summary.json` into a 3-touch cold email sequence (opener → bump → breakup) — or refuses to, if the account scored out of ICP.

Fifth repo in the portfolio and the framework-breadth proof: the same code-over-prompt discipline pattern as the LangGraph trilogy, expressed in CrewAI's native primitives (Flow gates + task guardrails) instead of graph nodes and conditional edges.

## Purpose and scope (locked 2026-06-11 grill-me session — don't re-litigate)

- **Breadth proof, not a production tool.** Upgrade to real use is a possible future phase.
- Input: ARA `summary.json` by file path only. No subprocess composition (MPA already proves that), no `brief.md`.
- Claims get IDs at load: `E1..En` (evidence), `H1..Hn` (pitch_hooks). Every factual statement in the copy must trace to one.
- eval-watch adapter is a fast-follow (v1.0.1), not a v1.0 blocker.
- Samples public: 1 strong-fit sequence + 1 refusal. Unpinned on GitHub, no launch post.

## Architecture

```
run.py → CampaignFlow (flow.py)
  @start  ingest          load summary.json → AccountContext with claim IDs
  @router input_gate      fit_score < gate.min_fit_score → "refused" (no LLM call)
  @listen refused         write refusal artifact
  @listen proceed         kickoff Crew: planner → copywriter → critic
                          revision loop: while verdict fails AND revisions < cap (code)
  @listen output gate     independent re-verification → render
```

- **Planner** allocates claim IDs to touches (campaign plan), it does NOT generate angles — ARA's `pitch_hooks` already did that. Plan guardrail rejects: unknown ids, claim reuse across touches, >max per touch.
- **Copywriter** writes the 3 touches; guardrail rejects: refs outside the touch's allocation, word budgets, subject rules, banned phrases, unknown merge fields.
- **Critic** judges what code can't: faithfulness (ref resolves but misrepresents), touch-job adherence (bump that repeats the opener), spam screen. Failure triggers ONE revision crew — cap enforced in `flow.py`, not in any prompt.
- Guardrails share a `RunContext` (guardrails.py) so the copy clamp can see the validated plan.
- Prompts use `<<TOKEN>>` substitution, NOT CrewAI's `{}` interpolation — JSON examples in prompts collide with it.
- All models via CrewAI's `LLM` class (1.x routes `anthropic/` to its native Anthropic provider; requires the `crewai[anthropic]` extra) — intentional deviation from the siblings' "Anthropic SDK direct" rule; adopting the framework's idiom IS the point of this repo. Verified on crewai 1.14.6.

## Commands

```bash
python run.py evals/fixtures/brightlane.example.summary.json   # generate
python run.py evals/fixtures/anthropic.com.summary.json        # watch the gate refuse
python evals/eval_runner.py                                    # full eval (~$0.20–0.40)
python evals/eval_runner.py --skip-llm                         # refusal goldens only, free
```

Outputs land in `outputs/`: `<domain>.sequence.md` (+ `artifacts.json`, `run.json`) or `<domain>.refusal.md`.

## File layout

```
flow.py            CampaignFlow — gates, revision cap, output gate
campaign_crew.py   agents, tasks, crew builders (initial + revision)
guardrails.py      clamp functions + RunContext
schemas.py         Pydantic models (CampaignPlan, SequenceDraft, CriticVerdict, RunMeta)
loader.py          summary.json → AccountContext with claim IDs
renderer.py        sequence.md / refusal.md / run.json / artifacts.json
prompts/           task description templates (<<TOKEN>> substitution)
config.yaml        models, gate threshold, budgets, banned phrases, sender
evals/             goldens + governance eval (see evals/rubric.md)
```
