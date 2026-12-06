#!/usr/bin/env python3
"""CLI runner for synthetic claim-ledger evaluation suites."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from claim_ledger import (
    ArithmeticCheck,
    Claim,
    EntityRecord,
    Evidence,
    MockJudge,
    VerificationPolicy,
    evaluate_ledger,
)
from claim_ledger.engine import parse_iso_utc


def run_eval_file(path: Path) -> tuple[int, int, list[str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    ref_time = parse_iso_utc(data["reference_time"])
    policy = VerificationPolicy(
        allowed_domains=tuple(data["policy"]["allowed_domains"]),
        max_age_hours=float(data["policy"]["max_age_hours"]),
    )
    registry = {
        r["entity_id"]: EntityRecord(
            entity_id=r["entity_id"],
            canonical_name=r["canonical_name"],
            team=r.get("team", ""),
            aliases=tuple(r.get("aliases", ())),
        )
        for r in data["registry"]
    }
    judge = MockJudge(reject_claim_ids=set(data.get("judge_reject_ids", [])))

    claims = []
    for c in data["cases"]:
        claims.append(
            Claim(
                claim_id=c["claim_id"],
                text=c["text"],
                entity_id=c["entity_id"],
                entity_name=c["entity_name"],
                evidence=tuple(Evidence(**e) for e in c.get("evidence", [])),
                arithmetic=tuple(
                    ArithmeticCheck(
                        op=a["op"],
                        operands=tuple(a["operands"]),
                        claimed_value=a["claimed_value"],
                        tolerance=a.get("tolerance", 0.01),
                    )
                    for a in c.get("arithmetic", [])
                ),
            )
        )

    results = evaluate_ledger(claims, policy, registry, ref_time, judge=judge)
    mismatches: list[str] = []
    for case, res in zip(data["cases"], results):
        if res.passed != case["expected_pass"]:
            mismatches.append(f"{res.claim_id}: passed={res.passed}, expected={case['expected_pass']} ({res.failures})")
            continue
        prefix = case.get("expected_failure_prefix")
        if prefix and not any(f.startswith(prefix) for f in res.failures):
            mismatches.append(f"{res.claim_id}: expected failure prefix '{prefix}', got {res.failures}")

    return len(results), len(mismatches), mismatches


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate a JSON claim-ledger benchmark.")
    parser.add_argument("eval_file", help="Path to eval JSON file")
    args = parser.parse_args()

    total, failed, mismatches = run_eval_file(Path(args.eval_file))
    if failed:
        for m in mismatches:
            print(f"MISMATCH: {m}", file=sys.stderr)
        return 1
    print(f"OK: {total}/{total} eval cases matched expected verdicts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
