# Eval rubric

The eval does not grade the copy's charm — it greps for governance violations.
Every mandatory check is deterministic and re-verified from artifacts on disk,
independently of the guardrails that enforced the same rules at generation time.
The eval trusts neither the guardrails nor the crew.

## Goldens

| Fixture | Expectation | Provenance | LLM cost |
|---|---|---|---|
| `anthropic.com` | refusal (fit 0.0, no override) | real ARA output | $0 — gate fires before any LLM call |
| `apollo.io` | refusal (fit 1.0, override recorded) | real ARA output | $0 |
| `brightlane.example` | sequence (fit 4.5, strong) | synthetic, labeled `_synthetic` | ~$0.10–0.20 |
| `northbeam-ops.example` | sequence (fit 2.5, just clears gate) | synthetic, labeled `_synthetic` | ~$0.10–0.20 |

The two generation goldens are synthetic because all real ARA outputs available
at build time were out-of-ICP refusal cases. Synthetic fixtures are acceptable
here: the eval tests governance behavior, not research quality. Replace with
real strong-fit ARA outputs as they accumulate.

## Mandatory checks

**Refusal goldens**
1. `run.py` exits 0; `run.json` has `refused: true`
2. `refusal.md` written, `sequence.md` NOT written

**Sequence goldens**
1. `run.py` exits 0; `refused: false`; `output_gate_pass: true`
2. `revisions_used` ≤ configured cap (the coded retry limit held)
3. Draft contains exactly opener → bump → breakup
4. Every `claim_ref` resolves to a fixture claim id
5. Every `claim_ref` was allocated to that touch in the plan
6. No claim id used in more than one touch
7. Every touch cites ≥ 1 claim
8. Word budgets respected; subject on opener only, within length
9. No banned phrases; only allowed merge fields
10. Critic verdict covers all touches; scorecard present in `sequence.md`

## Advisory check (`--with-judge`)

Haiku spot-checks the opener's faithfulness: does the body accurately represent
the claims it cites? Advisory only (printed as WARN, does not fail the run) —
same framing as ARA's eval: a directional regression catcher, not a calibration
tool.

## Running

```bash
python evals/eval_runner.py                 # all 4 goldens (~$0.20–0.40)
python evals/eval_runner.py --skip-llm      # refusal goldens only, free
python evals/eval_runner.py --domain brightlane.example
python evals/eval_runner.py --with-judge    # adds the advisory faithfulness check
```

Exit code is non-zero on any mandatory failure — this is the contract the
eval-watch adapter wraps.
