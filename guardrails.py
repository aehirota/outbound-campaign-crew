"""Code-enforced clamps, attached to CrewAI tasks as guardrail functions.

Each guardrail receives a TaskOutput and returns (bool, Any). On False the
framework re-prompts the agent with the error message, up to
guardrail_max_retries — the retry budget lives in config, not in any prompt.
"""

import json
import re
from typing import Any

from pydantic import BaseModel, ValidationError

from schemas import TOUCH_ORDER, AccountContext, CampaignPlan, CriticVerdict, SequenceDraft


class RunContext:
    """Shared between guardrails so the copy clamp can see the validated plan."""

    def __init__(self, account: AccountContext, cfg: dict):
        self.account = account
        self.cfg = cfg
        self.plan: CampaignPlan | None = None
        self.draft: SequenceDraft | None = None
        self.verdict: CriticVerdict | None = None


def parse_model(result: Any, model_cls: type[BaseModel]) -> BaseModel:
    pyd = getattr(result, "pydantic", None)
    if isinstance(pyd, model_cls):
        return pyd
    raw = result.raw if hasattr(result, "raw") else str(result)
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object found in output")
    return model_cls.model_validate(json.loads(raw[start : end + 1]))


def _touch_sequence_errors(touches: list, label: str) -> list[str]:
    names = [t.touch for t in touches]
    if names != TOUCH_ORDER:
        return [f"{label} must contain exactly the touches {TOUCH_ORDER} in order, got {names}"]
    return []


def make_plan_guardrail(ctx: RunContext):
    def validate_plan(result) -> tuple[bool, Any]:
        try:
            plan = parse_model(result, CampaignPlan)
        except (ValueError, ValidationError, json.JSONDecodeError) as e:
            return (False, f"Output must be a valid CampaignPlan JSON object: {e}")

        errors = _touch_sequence_errors(plan.touches, "plan")
        known = ctx.account.claim_ids()
        max_claims = ctx.cfg["sequence"]["max_claims_per_touch"]
        seen: dict[str, str] = {}
        for t in plan.touches:
            unknown = [c for c in t.claim_ids if c not in known]
            if unknown:
                errors.append(f"{t.touch}: unknown claim ids {unknown} — only use ids from the source claims list")
            if not t.claim_ids:
                errors.append(f"{t.touch}: must be assigned at least 1 claim id")
            if len(t.claim_ids) > max_claims:
                errors.append(f"{t.touch}: {len(t.claim_ids)} claims assigned, max is {max_claims}")
            for c in t.claim_ids:
                if c in seen:
                    errors.append(f"claim {c} assigned to both {seen[c]} and {t.touch} — each claim may appear in one touch only")
                seen[c] = t.touch

        if errors:
            return (False, "Plan rejected:\n- " + "\n- ".join(errors))
        ctx.plan = plan
        return (True, plan.model_dump_json())

    return validate_plan


def make_copy_guardrail(ctx: RunContext):
    merge_field_re = re.compile(r"\{\{[^}]*\}\}")

    def validate_copy(result) -> tuple[bool, Any]:
        try:
            draft = parse_model(result, SequenceDraft)
        except (ValueError, ValidationError, json.JSONDecodeError) as e:
            return (False, f"Output must be a valid SequenceDraft JSON object: {e}")
        if ctx.plan is None:
            return (False, "Internal: no validated campaign plan available")

        errors = _touch_sequence_errors(draft.touches, "draft")
        max_words = ctx.cfg["sequence"]["max_words"]
        subject_max = ctx.cfg["sequence"]["subject_max_chars"]
        banned = [p.lower() for p in ctx.cfg.get("banned_phrases", [])]
        allowed_fields = set(ctx.cfg.get("merge_fields", []))

        for t in draft.touches:
            allocated = ctx.plan.allocation(t.touch)
            stray = [c for c in t.claim_refs if c not in allocated]
            if stray:
                errors.append(f"{t.touch}: claim_refs {stray} were not allocated to this touch in the plan ({sorted(allocated)})")
            if not t.claim_refs:
                errors.append(f"{t.touch}: must reference at least 1 allocated claim")
            words = len(t.body.split())
            budget = max_words[t.touch]
            if words > budget:
                errors.append(f"{t.touch}: body is {words} words, budget is {budget}")
            if t.touch == "opener":
                if not t.subject:
                    errors.append("opener: subject is required")
                elif len(t.subject) > subject_max:
                    errors.append(f"opener: subject is {len(t.subject)} chars, max {subject_max}")
            elif t.subject:
                errors.append(f"{t.touch}: no subject allowed — bumps and breakups reply in-thread")
            low = t.body.lower()
            for phrase in banned:
                if phrase in low:
                    errors.append(f"{t.touch}: banned phrase used: \"{phrase}\"")
            for field in merge_field_re.findall(t.body):
                if field not in allowed_fields:
                    errors.append(f"{t.touch}: merge field {field} not in allowed set {sorted(allowed_fields)}")

        if errors:
            return (False, "Draft rejected:\n- " + "\n- ".join(errors))
        ctx.draft = draft
        return (True, draft.model_dump_json())

    return validate_copy


def make_critic_guardrail(ctx: RunContext):
    def validate_verdict(result) -> tuple[bool, Any]:
        try:
            verdict = parse_model(result, CriticVerdict)
        except (ValueError, ValidationError, json.JSONDecodeError) as e:
            return (False, f"Output must be a valid CriticVerdict JSON object: {e}")

        errors = _touch_sequence_errors(verdict.touches, "verdict")
        computed = all(t.passed for t in verdict.touches)
        if verdict.overall_pass != computed:
            errors.append(f"overall_pass={verdict.overall_pass} contradicts per-touch results (computed {computed})")
        failing = [t for t in verdict.touches if not t.passed and not t.reasons]
        for t in failing:
            errors.append(f"{t.touch}: failed checks must include at least one reason")

        if errors:
            return (False, "Verdict rejected:\n- " + "\n- ".join(errors))
        ctx.verdict = verdict
        return (True, verdict.model_dump_json())

    return validate_verdict
