import unittest
from datetime import datetime, timezone
from pathlib import Path

from claim_ledger import (
    Claim,
    EntityRecord,
    Evidence,
    JudgeVerdict,
    VerificationPolicy,
    verify_claim,
)
from scripts.run_eval import run_eval_file


class AlwaysPassJudge:
    def __init__(self):
        self.called = False

    def evaluate(self, claim: Claim) -> JudgeVerdict:
        self.called = True
        return JudgeVerdict(passed=True, reason="always pass")


class ClaimLedgerTest(unittest.TestCase):
    def test_synthetic_sports_eval_suite(self):
        eval_path = Path(__file__).resolve().parent.parent / "evals" / "synthetic_sports_eval.json"
        total, failed, mismatches = run_eval_file(eval_path)
        self.assertGreaterEqual(total, 8)
        self.assertEqual(failed, 0, f"Unexpected mismatches: {mismatches}")

    def test_judge_never_called_when_deterministic_checks_fail(self):
        policy = VerificationPolicy(allowed_domains=("stats.example.org",), max_age_hours=24)
        registry = {"p1": EntityRecord(entity_id="p1", canonical_name="Alex Mercer")}
        judge = AlwaysPassJudge()
        claim = Claim(claim_id="c-missing", text="Alex scored.", entity_id="p1", entity_name="Alex Mercer", evidence=())
        res = verify_claim(claim, policy, registry, datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc), judge=judge)
        self.assertFalse(res.passed)
        self.assertFalse(judge.called)

    def test_future_timestamp_rejected(self):
        policy = VerificationPolicy(allowed_domains=("stats.example.org",), max_age_hours=24)
        registry = {"p1": EntityRecord(entity_id="p1", canonical_name="Alex Mercer")}
        claim = Claim(
            claim_id="c-future",
            text="Alex scored.",
            entity_id="p1",
            entity_name="Alex Mercer",
            evidence=(
                Evidence(
                    source_url="https://stats.example.org/box/1",
                    published_at="2026-12-07T12:00:00Z",
                    snippet="Alex scored.",
                    entity_id="p1",
                ),
            ),
        )
        res = verify_claim(claim, policy, registry, datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc))
        self.assertFalse(res.passed)
        self.assertTrue(any("future" in f for f in res.failures))


if __name__ == "__main__":
    unittest.main()
