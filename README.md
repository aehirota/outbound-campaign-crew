# outbound-campaign-crew

Turns an [account-research-agent](https://github.com/aehirota/account-research-agent) brief into a 3-touch cold email sequence — opener, bump, breakup — where **every factual claim in the copy is traceable, in code, to a line of research evidence**. If the research layer scored the account out of ICP, the crew refuses to write at all.

Built with [CrewAI](https://github.com/crewAIInc/crewAI) (Flows + Crews). Fourth agent in a portfolio whose first three are LangGraph ([account-research-agent](https://github.com/aehirota/account-research-agent), [signal-monitor](https://github.com/aehirota/signal-monitor), [meeting-prep-agent](https://github.com/aehirota/meeting-prep-agent), plus [eval-watch](https://github.com/aehirota/eval-watch) as the discipline layer) — this repo exists to show the governance pattern survives a framework change.

## Same pattern, different primitives

The design rule across the portfolio: **the LLM never gets to decide whether the rules apply.** Structural constraints are enforced by code; the model only gets autonomy inside them. What changes per framework is only *where the code hooks in*:

| Governance mechanism | LangGraph (trilogy) | CrewAI (this repo) |
|---|---|---|
| Hard constraint on LLM output | clamp inside a node (`fit_score ≤ 1` in code) | `Task` guardrail function — validates, rejects, re-prompts |
| Routing on a deterministic condition | conditional edge | `@router` in a Flow |
| Refuse bad input before spending tokens | early node short-circuit | Flow input gate (`fit_score < 2.0` → no LLM call) |
| Critic-and-retry with a hard cap | critic node + `max_iterations` in graph state | critic task + revision crew, cap in Flow code |
| Final integrity check | compiler node re-validation | Flow output gate — re-verifies independently of guardrails |

## What it does

```
ARA summary.json ─→ input gate ─→ planner ─→ copywriter ─→ critic ─→ output gate ─→ sequence.md
                       │              │           │            │
                       │         plan guardrail  copy guardrail │ verdict fails → ONE revision
                       ▼         (allocation     (refs, budgets,│ crew; cap lives in Flow code
                  refusal.md      rules, code)    phrases, code)▼
```

1. **Load** — evidence and pitch hooks from the ARA summary get IDs (`E1..En`, `H1..Hn`). These are the only facts the crew is allowed to state.
2. **Input gate (code, $0)** — accounts below the fit threshold are refused. A recorded research override does not open the outbound gate.
3. **Planner** allocates claims to touches. Guardrail rejects: unknown IDs, the same claim in two touches, more than 3 claims per touch.
4. **Copywriter** writes the sequence, citing `claim_refs` per email. Guardrail rejects: refs outside the touch's allocation, blown word budgets, subjects anywhere but the opener, banned phrases, unknown merge fields.
5. **Critic** judges what code can't — faithfulness (a ref that *resolves* but is *misrepresented*), touch-job adherence (a bump that just repeats the opener), spam smell. A failing verdict triggers exactly one revision; the cap is in `flow.py`, not in a prompt.
6. **Output gate (code)** — re-verifies every ref independently before rendering. The output always includes the critic scorecard and the full source-claim list, used and unused.

## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # ANTHROPIC_API_KEY

python run.py evals/fixtures/brightlane.example.summary.json
# → outputs/brightlane.example.sequence.md (+ run.json, artifacts.json)

python run.py evals/fixtures/anthropic.com.summary.json
# → outputs/anthropic.com.refusal.md — the gate fires before any LLM call
```

Cost: ~$0.10–0.20 per generated sequence (all-Sonnet); refusals are free.

## Eval

```bash
python evals/eval_runner.py              # 4 goldens, ~$0.20–0.40
python evals/eval_runner.py --skip-llm   # refusal goldens only, $0
```

The eval doesn't grade the copy's charm — it greps for governance violations: refusal behavior, ref resolution, cross-touch reuse, budgets, banned phrases, the revision cap. Every check is deterministic and re-verified from disk artifacts, trusting neither the guardrails nor the crew. See [evals/rubric.md](evals/rubric.md). Exit code is the contract [eval-watch](https://github.com/aehirota/eval-watch)'s adapter wraps — this repo runs as eval-watch's fourth sibling (first non-LangGraph one) on its monthly cron since v1.1.

## Design notes

- **The planner doesn't generate angles.** ARA's `pitch_hooks` already are angles; a strategist agent rephrasing them would be theater. The planner's real job is *allocation* — which claim earns the opener, what the bump adds that's new, how the breakup closes. The allocation rules are then enforceable in code.
- **Why no subprocess composition** — [meeting-prep-agent](https://github.com/aehirota/meeting-prep-agent) already demonstrates live composition of sibling agents. This repo consumes ARA artifacts by file path; repeating the subprocess pattern would buy nothing.
- **CrewAI's idioms, not LangGraph's habits.** Models go through CrewAI's `LLM` abstraction (which in 1.x routes `anthropic/` models to its native Anthropic provider — `crewai[anthropic]`) rather than calling the SDK directly, and clamps are task guardrails rather than wrapper code fighting the framework. One exception: prompts use `<<TOKEN>>` substitution instead of CrewAI's `{}` interpolation, because JSON examples in task descriptions collide with it.
- Sender identity, gate threshold, budgets, and the banned-phrase list live in [config.yaml](config.yaml).

## Output example

Two live, unedited runs are checked in under [samples/](samples/): a full sequence for a strong-fit account ([brightlane.example.sequence.md](samples/brightlane.example.sequence.md)) and the gate refusing an out-of-ICP account ([anthropic.com.refusal.md](samples/anthropic.com.refusal.md)).

Each sequence ships with its own audit trail: the campaign plan table (touch → job → claims), per-email `claim_refs`, the critic scorecard, and the full numbered source-claim list. A sequence that fails critique even after revision is still written — flagged **do not send** — because an auditable failure beats a silent one.

MIT. Part of the [GTM Systems Lab](https://gtmsystemslab.com) portfolio.
