from typing import Literal, Optional

from pydantic import BaseModel, Field

TouchName = Literal["opener", "bump", "breakup"]

TOUCH_ORDER: list[str] = ["opener", "bump", "breakup"]


class SourceClaim(BaseModel):
    id: str
    kind: Literal["evidence", "pitch_hook"]
    text: str


class AccountContext(BaseModel):
    domain: str
    fit_score: float
    stage_guess: str = ""
    sector_guess: str = ""
    ai_posture: str = ""
    disqualifiers_hit: list[str] = Field(default_factory=list)
    override_reasoning: str = ""
    claims: list[SourceClaim] = Field(default_factory=list)

    def claim_ids(self) -> set[str]:
        return {c.id for c in self.claims}

    def claim(self, claim_id: str) -> Optional[SourceClaim]:
        return next((c for c in self.claims if c.id == claim_id), None)


class TouchPlan(BaseModel):
    touch: TouchName
    job: str
    claim_ids: list[str]


class CampaignPlan(BaseModel):
    persona: str
    narrative_arc: str
    touches: list[TouchPlan]

    def allocation(self, touch: str) -> set[str]:
        return next((set(t.claim_ids) for t in self.touches if t.touch == touch), set())


class EmailTouch(BaseModel):
    touch: TouchName
    subject: Optional[str] = None
    body: str
    claim_refs: list[str]


class SequenceDraft(BaseModel):
    touches: list[EmailTouch]


class TouchVerdict(BaseModel):
    touch: TouchName
    faithfulness: bool
    job_adherence: bool
    spam_screen: bool
    reasons: list[str] = Field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.faithfulness and self.job_adherence and self.spam_screen


class CriticVerdict(BaseModel):
    touches: list[TouchVerdict]
    overall_pass: bool
    summary: str = ""


class RunMeta(BaseModel):
    domain: str
    fit_score: float
    refused: bool
    refusal_reason: str = ""
    revisions_used: int = 0
    verdict_overall_pass: Optional[bool] = None
    output_gate_pass: Optional[bool] = None
    claim_refs_used: list[str] = Field(default_factory=list)
