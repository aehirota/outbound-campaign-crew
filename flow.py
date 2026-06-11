from pathlib import Path

import yaml
from crewai.flow.flow import Flow, listen, router, start
from pydantic import BaseModel

from campaign_crew import build_initial_crew, build_revision_crew
from guardrails import RunContext
from loader import load_account
from renderer import render_refusal, render_sequence
from schemas import RunMeta


class CampaignState(BaseModel):
    summary_path: str = ""
    outdir: str = "outputs"
    config_path: str = ""
    refused: bool = False
    refusal_reason: str = ""
    revisions_used: int = 0


class CampaignFlow(Flow[CampaignState]):
    """Deterministic backbone. Gates and caps live here; autonomy lives in the crew."""

    @start()
    def ingest(self):
        config_path = self.state.config_path or str(Path(__file__).parent / "config.yaml")
        self.cfg = yaml.safe_load(Path(config_path).read_text())
        self.account = load_account(self.state.summary_path)
        self.ctx = RunContext(self.account, self.cfg)

    @router(ingest)
    def input_gate(self):
        min_fit = self.cfg["gate"]["min_fit_score"]
        if self.account.fit_score < min_fit:
            self.state.refused = True
            parts = [f"ICP fit score {self.account.fit_score} is below the gate minimum of {min_fit}."]
            if self.account.disqualifiers_hit:
                parts.append(f"Disqualifiers hit: {', '.join(self.account.disqualifiers_hit)}.")
            if self.account.override_reasoning:
                parts.append(
                    "ARA recorded override reasoning, but the score stands below the outbound "
                    "threshold — research overrides do not open the outbound gate."
                )
            self.state.refusal_reason = " ".join(parts)
            return "refused"
        return "proceed"

    @listen("refused")
    def write_refusal(self):
        meta = RunMeta(
            domain=self.account.domain,
            fit_score=self.account.fit_score,
            refused=True,
            refusal_reason=self.state.refusal_reason,
        )
        return render_refusal(self.account, meta, self.state.outdir)

    @listen("proceed")
    def generate(self):
        build_initial_crew(self.ctx).kickoff()
        max_revisions = self.cfg["revision"]["max_revisions"]
        while (
            self.ctx.verdict is not None
            and not self.ctx.verdict.overall_pass
            and self.state.revisions_used < max_revisions
        ):
            self.state.revisions_used += 1
            build_revision_crew(self.ctx).kickoff()
        return "generated"

    @listen(generate)
    def output_gate_and_render(self):
        ctx = self.ctx
        if ctx.plan is None or ctx.draft is None or ctx.verdict is None:
            raise RuntimeError("crew finished without validated plan/draft/verdict — guardrails exhausted")

        gate_errors = self._output_gate()
        used = sorted({ref for t in ctx.draft.touches for ref in t.claim_refs})
        meta = RunMeta(
            domain=self.account.domain,
            fit_score=self.account.fit_score,
            refused=False,
            revisions_used=self.state.revisions_used,
            verdict_overall_pass=ctx.verdict.overall_pass,
            output_gate_pass=not gate_errors,
            claim_refs_used=used,
        )
        if gate_errors:
            raise RuntimeError("output gate failed: " + "; ".join(gate_errors))
        return render_sequence(self.account, ctx.plan, ctx.draft, ctx.verdict, meta, self.state.outdir)

    def _output_gate(self) -> list[str]:
        """Independent re-verification — trusts neither guardrails nor the crew."""
        errors = []
        known = self.account.claim_ids()
        seen: set[str] = set()
        if len(self.ctx.draft.touches) != 3:
            errors.append(f"expected 3 touches, got {len(self.ctx.draft.touches)}")
        for t in self.ctx.draft.touches:
            for ref in t.claim_refs:
                if ref not in known:
                    errors.append(f"{t.touch}: claim_ref {ref} does not resolve")
                if ref in seen:
                    errors.append(f"claim {ref} reused across touches")
                seen.add(ref)
        return errors
