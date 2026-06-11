import json
from pathlib import Path

from schemas import AccountContext, SourceClaim


def load_account(summary_path: str | Path) -> AccountContext:
    data = json.loads(Path(summary_path).read_text())
    icp = data.get("icp_fit", {})
    gtm = data.get("gtm_maturity", {})

    claims = [
        SourceClaim(id=f"E{i + 1}", kind="evidence", text=text)
        for i, text in enumerate(icp.get("evidence", []))
    ]
    claims += [
        SourceClaim(id=f"H{i + 1}", kind="pitch_hook", text=text)
        for i, text in enumerate(gtm.get("pitch_hooks", []))
    ]

    return AccountContext(
        domain=data["domain"],
        fit_score=icp.get("score", 0.0),
        stage_guess=icp.get("stage_guess", "") or "",
        sector_guess=icp.get("sector_guess", "") or "",
        ai_posture=gtm.get("ai_posture", "") or "",
        disqualifiers_hit=icp.get("disqualifiers_hit", []) or [],
        override_reasoning=icp.get("override_reasoning", "") or "",
        claims=claims,
    )


def render_claims(account: AccountContext) -> str:
    lines = [f"[{c.id}] ({c.kind}) {c.text}" for c in account.claims]
    return "\n".join(lines)
