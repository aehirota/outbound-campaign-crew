from pathlib import Path

from crewai import LLM, Agent, Crew, Process, Task

from guardrails import RunContext, make_copy_guardrail, make_critic_guardrail, make_plan_guardrail
from loader import render_claims

PROMPTS = Path(__file__).parent / "prompts"


def _template(name: str, tokens: dict[str, str]) -> str:
    text = (PROMPTS / name).read_text()
    for key, value in tokens.items():
        text = text.replace(f"<<{key}>>", value)
    return text


def _account_block(ctx: RunContext) -> str:
    a = ctx.account
    return (
        f"Domain: {a.domain}\n"
        f"ICP fit score: {a.fit_score}/5\n"
        f"Stage: {a.stage_guess}\n"
        f"Sector: {a.sector_guess}\n"
        f"AI posture: {a.ai_posture}"
    )


def _common_tokens(ctx: RunContext) -> dict[str, str]:
    cfg = ctx.cfg
    sender = cfg["sender"]
    seq = cfg["sequence"]
    return {
        "ACCOUNT": _account_block(ctx),
        "CLAIMS": render_claims(ctx.account),
        "SENDER": f"{sender['name']} — {sender['brand']}. {sender['offer']}",
        "CTA": sender["cta"],
        "MAX_CLAIMS": str(seq["max_claims_per_touch"]),
        "OPENER_WORDS": str(seq["max_words"]["opener"]),
        "BUMP_WORDS": str(seq["max_words"]["bump"]),
        "BREAKUP_WORDS": str(seq["max_words"]["breakup"]),
        "SUBJECT_MAX": str(seq["subject_max_chars"]),
        "MERGE_FIELDS": ", ".join(cfg["merge_fields"]),
        "BANNED": "; ".join(f'"{p}"' for p in cfg["banned_phrases"]),
    }


def _llm(ctx: RunContext, role: str) -> LLM:
    models = ctx.cfg["models"]
    return LLM(model=models[role], temperature=models.get("temperature", 0.4))


def _agents(ctx: RunContext) -> dict[str, Agent]:
    return {
        "planner": Agent(
            role="Outbound Campaign Planner",
            goal="Allocate the strongest available claims across a 3-touch sequence so each touch has a distinct job",
            backstory="A senior outbound strategist who plans campaigns before a word of copy is written, and never lets a sequence repeat itself.",
            llm=_llm(ctx, "planner"),
            verbose=False,
        ),
        "copywriter": Agent(
            role="Cold Email Copywriter",
            goal="Write plain, specific, operator-to-operator cold emails that only state facts backed by allocated claims",
            backstory="A copywriter who treats every unsourced statement as a defect and every wasted word as a cost.",
            llm=_llm(ctx, "copywriter"),
            verbose=False,
        ),
        "critic": Agent(
            role="Sequence Critic",
            goal="Reject copy that misrepresents its sources, repeats itself across touches, or reads as template spam",
            backstory="A revenue leader who has deleted ten thousand bad cold emails and remembers why, every time.",
            llm=_llm(ctx, "critic"),
            verbose=False,
        ),
    }


def build_initial_crew(ctx: RunContext) -> Crew:
    tokens = _common_tokens(ctx)
    agents = _agents(ctx)

    plan_task = Task(
        description=_template("planner.md", tokens),
        expected_output="A CampaignPlan JSON object",
        agent=agents["planner"],
        guardrails=[make_plan_guardrail(ctx)],
        guardrail_max_retries=ctx.cfg["guardrail_max_retries"],
    )
    copy_task = Task(
        description=_template(
            "copywriter.md",
            tokens | {"PLAN": "Use the validated campaign plan provided in the task context."},
        ),
        expected_output="A SequenceDraft JSON object",
        agent=agents["copywriter"],
        context=[plan_task],
        guardrails=[make_copy_guardrail(ctx)],
        guardrail_max_retries=ctx.cfg["guardrail_max_retries"],
    )
    critic_task = Task(
        description=_template(
            "critic.md",
            tokens | {
                "PLAN": "Provided in the task context (planning task output).",
                "DRAFT": "Provided in the task context (copywriting task output).",
            },
        ),
        expected_output="A CriticVerdict JSON object",
        agent=agents["critic"],
        context=[plan_task, copy_task],
        guardrails=[make_critic_guardrail(ctx)],
        guardrail_max_retries=ctx.cfg["guardrail_max_retries"],
    )

    return Crew(
        agents=list(agents.values()),
        tasks=[plan_task, copy_task, critic_task],
        process=Process.sequential,
        verbose=False,
    )


def build_revision_crew(ctx: RunContext) -> Crew:
    """Copywriter retakes the draft with the critic's verdict; critic re-judges.

    The plan is frozen — revision never re-plans. The number of times this crew
    may run is capped in the Flow, in code, not here and not in any prompt.
    """
    tokens = _common_tokens(ctx)
    agents = _agents(ctx)
    plan_json = ctx.plan.model_dump_json(indent=2)

    revise_task = Task(
        description=_template(
            "copywriter_revision.md",
            tokens | {
                "PLAN": plan_json,
                "DRAFT": ctx.draft.model_dump_json(indent=2),
                "VERDICT": ctx.verdict.model_dump_json(indent=2),
            },
        ),
        expected_output="A revised SequenceDraft JSON object",
        agent=agents["copywriter"],
        guardrails=[make_copy_guardrail(ctx)],
        guardrail_max_retries=ctx.cfg["guardrail_max_retries"],
    )
    critic_task = Task(
        description=_template(
            "critic.md",
            tokens | {
                "PLAN": plan_json,
                "DRAFT": "Provided in the task context (revised draft).",
            },
        ),
        expected_output="A CriticVerdict JSON object",
        agent=agents["critic"],
        context=[revise_task],
        guardrails=[make_critic_guardrail(ctx)],
        guardrail_max_retries=ctx.cfg["guardrail_max_retries"],
    )

    return Crew(
        agents=[agents["copywriter"], agents["critic"]],
        tasks=[revise_task, critic_task],
        process=Process.sequential,
        verbose=False,
    )
