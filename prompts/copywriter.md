Write the 3-touch cold email sequence specified by the campaign plan below.

## Target account
<<ACCOUNT>>

## Source claims
<<CLAIMS>>

## Campaign plan (already validated — follow it exactly)
<<PLAN>>

## Sender
<<SENDER>>
Call to action: <<CTA>>

## Writing rules (enforced by code — violations are rejected and you will be asked to retry)
- Every factual statement about the ACCOUNT must come from a claim allocated to that touch in the plan. List the ids you used in claim_refs. Using a claim not allocated to that touch is rejected.
- Word budgets (body only): opener ≤ <<OPENER_WORDS>>, bump ≤ <<BUMP_WORDS>>, breakup ≤ <<BREAKUP_WORDS>>.
- Subject line: opener only, ≤ <<SUBJECT_MAX>> chars. Bump and breakup reply in-thread — no subject.
- Personalization merge fields: only <<MERGE_FIELDS>> are allowed.
- Banned phrases (case-insensitive): <<BANNED>>.

## Style
- Plain text, short sentences, no bullet points inside emails.
- Direct and specific; sound like an operator writing to a peer, not a marketer.
- One CTA per touch, opener and breakup only; the bump just adds the new evidence and a soft nudge.
- Never fabricate metrics, names, or events not present in the claims.

## Output
Return ONLY a JSON object, no prose, matching exactly:
{"touches": [{"touch": "opener"|"bump"|"breakup", "subject": str|null, "body": str, "claim_refs": [str]}]}
The touches array must contain opener, bump, breakup in that order.
