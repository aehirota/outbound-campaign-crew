import json
from pathlib import Path

from schemas import AccountContext, CampaignPlan, CriticVerdict, RunMeta, SequenceDraft

CHECK = {True: "pass", False: "FAIL"}


def _write(outdir: str, filename: str, content: str) -> str:
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / filename
    path.write_text(content)
    return str(path)


def render_refusal(account: AccountContext, meta: RunMeta, outdir: str) -> str:
    _write(outdir, f"{account.domain}.run.json", meta.model_dump_json(indent=2))
    lines = [
        f"# Refused — {account.domain}",
        "",
        "No outbound sequence was generated for this account.",
        "",
        f"**Reason:** {meta.refusal_reason}",
        "",
        "This is the input gate working as designed: the campaign crew does not write",
        "outbound to accounts the research layer scored out of ICP. No LLM call was made.",
    ]
    return _write(outdir, f"{account.domain}.refusal.md", "\n".join(lines) + "\n")


def render_sequence(
    account: AccountContext,
    plan: CampaignPlan,
    draft: SequenceDraft,
    verdict: CriticVerdict,
    meta: RunMeta,
    outdir: str,
) -> str:
    _write(outdir, f"{account.domain}.run.json", meta.model_dump_json(indent=2))
    artifacts = {
        "plan": plan.model_dump(),
        "draft": draft.model_dump(),
        "verdict": verdict.model_dump(),
    }
    _write(outdir, f"{account.domain}.artifacts.json", json.dumps(artifacts, indent=2))

    lines = [f"# Outbound sequence — {account.domain}", ""]
    if not verdict.overall_pass:
        lines += [
            "> **FAILED critic review after the revision cap — do not send.**",
            "> Shipped anyway for auditability; see the scorecard below.",
            "",
        ]
    lines += [
        f"ICP fit {account.fit_score}/5 · {account.stage_guess} · {account.sector_guess} · "
        f"revisions used: {meta.revisions_used}",
        "",
        "## Campaign plan",
        "",
        f"**Persona:** {plan.persona}",
        f"**Arc:** {plan.narrative_arc}",
        "",
        "| Touch | Job | Claims allocated |",
        "|---|---|---|",
    ]
    for t in plan.touches:
        lines.append(f"| {t.touch} | {t.job} | {', '.join(t.claim_ids)} |")

    titles = {"opener": "1 — Opener", "bump": "2 — Bump", "breakup": "3 — Breakup"}
    for t in draft.touches:
        lines += ["", f"## {titles[t.touch]}", ""]
        if t.subject:
            lines += [f"**Subject:** {t.subject}", ""]
        lines += [t.body, "", f"*Claims used: {', '.join(t.claim_refs)}*"]

    lines += [
        "",
        "## Critic scorecard",
        "",
        "| Touch | Faithfulness | Job adherence | Spam screen |",
        "|---|---|---|---|",
    ]
    for v in verdict.touches:
        lines.append(
            f"| {v.touch} | {CHECK[v.faithfulness]} | {CHECK[v.job_adherence]} | {CHECK[v.spam_screen]} |"
        )
    reasons = [f"- {v.touch}: {r}" for v in verdict.touches for r in v.reasons]
    if reasons:
        lines += ["", "**Notes:**"] + reasons
    if verdict.summary:
        lines += ["", f"**Summary:** {verdict.summary}"]

    lines += ["", "## Source claims", ""]
    for c in account.claims:
        marker = " (unused)" if c.id not in meta.claim_refs_used else ""
        lines.append(f"- **{c.id}**{marker} — {c.text}")

    return _write(outdir, f"{account.domain}.sequence.md", "\n".join(lines) + "\n")
