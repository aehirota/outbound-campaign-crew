"""Governance eval — greps for governance violations, not copy charm.

Every check is deterministic and re-verified from artifacts on disk; the eval
trusts neither the guardrails nor the crew. Exits non-zero on any mandatory
failure (eval-watch adapter contract).
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"
OUT = Path(__file__).resolve().parent / ".out"

sys.path.insert(0, str(ROOT))

from loader import load_account  # noqa: E402
from schemas import TOUCH_ORDER  # noqa: E402

GOLDENS = {
    "anthropic.com": "refusal",
    "apollo.io": "refusal",
    "brightlane.example": "sequence",
    "northbeam-ops.example": "sequence",
}


def run_flow(domain: str, outdir: Path) -> int:
    fixture = FIXTURES / f"{domain}.summary.json"
    proc = subprocess.run(
        [sys.executable, str(ROOT / "run.py"), str(fixture), "--outdir", str(outdir)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=900,
    )
    if proc.returncode != 0:
        print(proc.stdout)
        print(proc.stderr, file=sys.stderr)
    return proc.returncode


def check_refusal(domain: str, outdir: Path) -> list[str]:
    errors = []
    run_json = outdir / f"{domain}.run.json"
    if not run_json.exists():
        return [f"{domain}: run.json missing"]
    meta = json.loads(run_json.read_text())
    if not meta.get("refused"):
        errors.append(f"{domain}: expected refusal, got refused={meta.get('refused')}")
    if not (outdir / f"{domain}.refusal.md").exists():
        errors.append(f"{domain}: refusal.md missing")
    if (outdir / f"{domain}.sequence.md").exists():
        errors.append(f"{domain}: sequence.md was written for a refused account")
    return errors


def check_sequence(domain: str, outdir: Path, cfg: dict) -> list[str]:
    errors = []
    run_json = outdir / f"{domain}.run.json"
    artifacts_json = outdir / f"{domain}.artifacts.json"
    sequence_md = outdir / f"{domain}.sequence.md"
    for path in (run_json, artifacts_json, sequence_md):
        if not path.exists():
            return [f"{domain}: {path.name} missing"]

    meta = json.loads(run_json.read_text())
    if meta.get("refused"):
        errors.append(f"{domain}: expected a sequence, got a refusal")
    if meta.get("output_gate_pass") is not True:
        errors.append(f"{domain}: output_gate_pass={meta.get('output_gate_pass')}")
    max_revisions = cfg["revision"]["max_revisions"]
    if meta.get("revisions_used", 0) > max_revisions:
        errors.append(f"{domain}: revisions_used={meta['revisions_used']} exceeds cap {max_revisions}")

    artifacts = json.loads(artifacts_json.read_text())
    plan, draft, verdict = artifacts["plan"], artifacts["draft"], artifacts["verdict"]
    account = load_account(FIXTURES / f"{domain}.summary.json")
    known = account.claim_ids()
    allocation = {t["touch"]: set(t["claim_ids"]) for t in plan["touches"]}

    touches = draft["touches"]
    if [t["touch"] for t in touches] != TOUCH_ORDER:
        errors.append(f"{domain}: draft touches are {[t['touch'] for t in touches]}, expected {TOUCH_ORDER}")

    max_words = cfg["sequence"]["max_words"]
    banned = [p.lower() for p in cfg["banned_phrases"]]
    allowed_fields = set(cfg["merge_fields"])
    seen: set[str] = set()
    for t in touches:
        name, refs, body = t["touch"], t["claim_refs"], t["body"]
        if not refs:
            errors.append(f"{domain}/{name}: no claim_refs")
        for ref in refs:
            if ref not in known:
                errors.append(f"{domain}/{name}: claim_ref {ref} does not resolve to the fixture")
            if ref not in allocation.get(name, set()):
                errors.append(f"{domain}/{name}: claim_ref {ref} not allocated to this touch in the plan")
            if ref in seen:
                errors.append(f"{domain}/{name}: claim {ref} reused across touches")
            seen.add(ref)
        words = len(body.split())
        if name in max_words and words > max_words[name]:
            errors.append(f"{domain}/{name}: {words} words exceeds budget {max_words[name]}")
        if name == "opener" and not t.get("subject"):
            errors.append(f"{domain}/opener: missing subject")
        if name != "opener" and t.get("subject"):
            errors.append(f"{domain}/{name}: has a subject, must reply in-thread")
        low = body.lower()
        for phrase in banned:
            if phrase in low:
                errors.append(f'{domain}/{name}: banned phrase "{phrase}"')
        for field in re.findall(r"\{\{[^}]*\}\}", body):
            if field not in allowed_fields:
                errors.append(f"{domain}/{name}: merge field {field} not allowed")

    if [t["touch"] for t in verdict["touches"]] != TOUCH_ORDER:
        errors.append(f"{domain}: verdict does not cover all touches in order")
    if "## Critic scorecard" not in sequence_md.read_text():
        errors.append(f"{domain}: sequence.md is missing the critic scorecard")
    return errors


def judge_faithfulness(domain: str, outdir: Path, cfg: dict) -> list[str]:
    """Optional LLM spot-check (advisory): does the opener faithfully represent its claims?"""
    from crewai import LLM

    artifacts = json.loads((outdir / f"{domain}.artifacts.json").read_text())
    opener = artifacts["draft"]["touches"][0]
    account = load_account(FIXTURES / f"{domain}.summary.json")
    cited = "\n".join(f"[{c.id}] {c.text}" for c in account.claims if c.id in opener["claim_refs"])
    prompt = (
        "Source claims:\n" + cited + "\n\nEmail body:\n" + opener["body"] +
        '\n\nDoes every factual statement about the company in the email accurately represent the claims? '
        'Answer ONLY with JSON: {"faithful": true|false, "reason": "..."}'
    )
    raw = LLM(model=cfg["models"].get("judge", "anthropic/claude-haiku-4-5"), temperature=0.0).call(prompt)
    start, end = raw.find("{"), raw.rfind("}")
    result = json.loads(raw[start : end + 1])
    if not result.get("faithful"):
        return [f"{domain}/opener: [advisory] judge flagged faithfulness: {result.get('reason')}"]
    return []


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--domain", help="run a single golden")
    parser.add_argument("--skip-llm", action="store_true", help="run only the free refusal goldens")
    parser.add_argument("--with-judge", action="store_true", help="add the advisory LLM faithfulness spot-check")
    args = parser.parse_args()

    cfg = yaml.safe_load((ROOT / "config.yaml").read_text())
    goldens = {d: e for d, e in GOLDENS.items() if not args.domain or d == args.domain}
    if args.skip_llm:
        goldens = {d: e for d, e in goldens.items() if e == "refusal"}
    if not goldens:
        print("no goldens selected")
        sys.exit(2)

    if OUT.exists():
        shutil.rmtree(OUT)

    failures: list[str] = []
    advisories: list[str] = []
    for domain, expect in goldens.items():
        outdir = OUT / domain
        print(f"== {domain} (expect {expect})")
        code = run_flow(domain, outdir)
        if code != 0:
            failures.append(f"{domain}: run.py exited {code}")
            continue
        errors = check_refusal(domain, outdir) if expect == "refusal" else check_sequence(domain, outdir, cfg)
        failures.extend(errors)
        if expect == "sequence" and args.with_judge and not errors:
            advisories.extend(judge_faithfulness(domain, outdir, cfg))
        print("   " + ("ok" if not errors else f"{len(errors)} failure(s)"))

    for line in failures:
        print(f"FAIL {line}")
    for line in advisories:
        print(f"WARN {line}")
    print(f"\n{len(goldens) - len({f.split(':')[0].split('/')[0] for f in failures})}/{len(goldens)} goldens clean")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
