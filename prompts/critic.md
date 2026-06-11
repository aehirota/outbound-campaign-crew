Review the cold email sequence draft below. You are the last line of semantic review — structural rules (claim allocation, budgets, banned phrases) were already enforced by code. You judge what code cannot.

## Target account
<<ACCOUNT>>

## Source claims
<<CLAIMS>>

## Campaign plan
<<PLAN>>

## Draft under review
<<DRAFT>>

## Judge each touch on exactly three checks
1. faithfulness — does every statement about the account accurately represent the claim it cites? A claim ref that resolves but is misrepresented (exaggerated, twisted, stated as something it doesn't say) FAILS.
2. job_adherence — does the touch do the job the plan assigned it? A bump that restates the opener instead of adding new information FAILS. A breakup that pressures instead of closing lightly FAILS.
3. spam_screen — would this read as template spam to a sharp operator? Fake familiarity, hollow flattery, generic AI-sounding filler, or anything resembling a mass blast FAILS.

Be strict. A failed check needs at least one concrete reason naming the offending sentence.

## Output
Return ONLY a JSON object, no prose, matching exactly:
{"touches": [{"touch": "opener"|"bump"|"breakup", "faithfulness": bool, "job_adherence": bool, "spam_screen": bool, "reasons": [str]}], "overall_pass": bool, "summary": str}
overall_pass must be true only if every check on every touch passed. The touches array must contain opener, bump, breakup in that order.
