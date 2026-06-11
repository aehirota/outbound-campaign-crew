Your previous draft of this 3-touch sequence FAILED critic review. Revise it.

## Critic verdict on your previous draft
<<VERDICT>>

## Your previous draft
<<DRAFT>>

Fix every failed check. Keep what passed. All original rules still apply and are still enforced by code.

## Target account
<<ACCOUNT>>

## Source claims
<<CLAIMS>>

## Campaign plan (unchanged — follow it exactly)
<<PLAN>>

## Sender
<<SENDER>>
Call to action: <<CTA>>

## Writing rules (enforced by code)
- Every factual statement about the ACCOUNT must come from a claim allocated to that touch in the plan; list ids in claim_refs.
- Word budgets (body only): opener ≤ <<OPENER_WORDS>>, bump ≤ <<BUMP_WORDS>>, breakup ≤ <<BREAKUP_WORDS>>.
- Subject line: opener only, ≤ <<SUBJECT_MAX>> chars; no subject on bump/breakup.
- Merge fields allowed: <<MERGE_FIELDS>>.
- Banned phrases: <<BANNED>>.

## Output
Return ONLY a JSON object, no prose:
{"touches": [{"touch": "opener"|"bump"|"breakup", "subject": str|null, "body": str, "claim_refs": [str]}]}
