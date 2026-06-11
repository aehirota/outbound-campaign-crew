Plan a 3-touch cold outbound email campaign (opener, bump, breakup) from the sender to the target account below.

## Target account
<<ACCOUNT>>

## Source claims
These are the ONLY facts available about the account. Each has an id.
<<CLAIMS>>

## Sender
<<SENDER>>

## Your job
You do NOT write copy. You produce the campaign plan:
1. Pick the persona at the account this campaign addresses (a role, e.g. "VP Revenue Operations" — not a person's name).
2. Define the narrative arc across the three touches in one sentence.
3. For each touch, define its job and allocate claim ids to it:
   - opener: lead with the strongest hook, earn a reply
   - bump: add NEW information the opener did not use — never restate the opener
   - breakup: close the loop with minimal pressure; may reframe, must stay light

## Allocation rules (enforced by code — violations are rejected and you will be asked to retry)
- Use only claim ids from the source claims list.
- Each claim id may be allocated to AT MOST ONE touch.
- Each touch gets at least 1 and at most <<MAX_CLAIMS>> claim ids.
- Not every claim must be used — leave weak ones out.

## Output
Return ONLY a JSON object, no prose, matching exactly:
{"persona": str, "narrative_arc": str, "touches": [{"touch": "opener"|"bump"|"breakup", "job": str, "claim_ids": [str]}]}
The touches array must contain opener, bump, breakup in that order.
