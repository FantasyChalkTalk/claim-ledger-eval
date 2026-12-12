"""Deterministic claim-ledger verification engine with pluggable semantic judge."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Protocol
from urllib.parse import urlparse


def parse_iso_utc(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


@dataclass(frozen=True)
class EntityRecord:
    entity_id: str
    canonical_name: str
    team: str = ""
    aliases: tuple[str, ...] = ()


@dataclass(frozen=True)
class Evidence:
    source_url: str
    published_at: str
    snippet: str
    entity_id: str = ""


@dataclass(frozen=True)
class ArithmeticCheck:
    op: str  # "sum" | "avg" | "pct"
    operands: tuple[float, ...]
    claimed_value: float
    tolerance: float = 0.01


@dataclass(frozen=True)
class Claim:
    claim_id: str
    text: str
    entity_id: str
    entity_name: str
    evidence: tuple[Evidence, ...] = ()
    arithmetic: tuple[ArithmeticCheck, ...] = ()


@dataclass(frozen=True)
class VerificationPolicy:
    allowed_domains: tuple[str, ...]
    max_age_hours: float = 72.0
    max_future_skew_minutes: float = 5.0


@dataclass(frozen=True)
class JudgeVerdict:
    passed: bool
    reason: str = ""


class Judge(Protocol):
    def evaluate(self, claim: Claim) -> JudgeVerdict:
        ...


class MockJudge:
    """Deterministic mock semantic judge for tests and offline evals."""

    def __init__(self, reject_claim_ids: set[str] | None = None):
        self.reject_claim_ids = reject_claim_ids or set()

    def evaluate(self, claim: Claim) -> JudgeVerdict:
        if claim.claim_id in self.reject_claim_ids:
            return JudgeVerdict(passed=False, reason="Semantic judge flagged unsupported nuance")
        return JudgeVerdict(passed=True, reason="Semantic check passed")


@dataclass
class VerificationResult:
    claim_id: str
    passed: bool
    failures: list[str] = field(default_factory=list)
    judge_verdict: JudgeVerdict | None = None


def check_provenance(claim: Claim, policy: VerificationPolicy) -> list[str]:
    if not claim.evidence:
        return ["provenance: missing evidence"]
    failures: list[str] = []
    allowed = {d.lower() for d in policy.allowed_domains}
    for idx, ev in enumerate(claim.evidence):
        parsed = urlparse(ev.source_url)
        host = (parsed.hostname or "").lower()
        if parsed.scheme not in ("http", "https") or not host:
            failures.append(f"provenance[{idx}]: invalid source URL")
            continue
        if not any(host == d or host.endswith(f".{d}") for d in allowed):
            failures.append(f"provenance[{idx}]: domain '{host}' not in allowlist")
        if not ev.snippet.strip():
            failures.append(f"provenance[{idx}]: empty evidence snippet")
    return failures


def check_freshness(claim: Claim, policy: VerificationPolicy, reference_time: datetime) -> list[str]:
    failures: list[str] = []
    max_age = timedelta(hours=policy.max_age_hours)
    max_skew = timedelta(minutes=policy.max_future_skew_minutes)
    for idx, ev in enumerate(claim.evidence):
        try:
            pub = parse_iso_utc(ev.published_at)
        except ValueError:
            failures.append(f"freshness[{idx}]: invalid ISO timestamp")
            continue
        age = reference_time - pub
        if age < -max_skew:
            failures.append(f"freshness[{idx}]: timestamp is in the future")
        elif age > max_age:
            failures.append(f"freshness[{idx}]: evidence age {age.total_seconds()/3600:.1f}h exceeds {policy.max_age_hours}h")
    return failures


def check_entity_identity(claim: Claim, registry: dict[str, EntityRecord]) -> list[str]:
    if not isinstance(claim.entity_id, str) or not claim.entity_id.strip():
        return ["identity: missing or invalid claim entity_id"]
    record = registry.get(claim.entity_id)
    if record is None:
        return [f"identity: unknown entity_id '{claim.entity_id}'"]
    if record.entity_id != claim.entity_id:
        return [f"identity: registry record '{record.entity_id}' does not match key '{claim.entity_id}'"]
    valid_names = {record.canonical_name.lower(), *(a.lower() for a in record.aliases)}
    failures: list[str] = []
    if claim.entity_name.lower() not in valid_names:
        failures.append(
            f"identity: entity_name '{claim.entity_name}' does not match canonical '{record.canonical_name}'"
        )
    for idx, ev in enumerate(claim.evidence):
        if not isinstance(ev.entity_id, str) or not ev.entity_id.strip():
            failures.append(f"identity[{idx}]: missing evidence entity_id")
        elif ev.entity_id != claim.entity_id:
            failures.append(
                f"identity[{idx}]: evidence entity_id '{ev.entity_id}' != claim entity_id '{claim.entity_id}'"
            )
    return failures


def check_arithmetic(claim: Claim) -> list[str]:
    failures: list[str] = []
    for idx, chk in enumerate(claim.arithmetic):
        if not chk.operands:
            failures.append(f"arithmetic[{idx}]: no operands")
            continue
        if chk.op == "sum":
            expected = sum(chk.operands)
        elif chk.op == "avg":
            expected = sum(chk.operands) / len(chk.operands)
        elif chk.op == "pct":
            if len(chk.operands) != 2 or chk.operands[1] == 0:
                failures.append(f"arithmetic[{idx}]: pct requires (numerator, non-zero denominator)")
                continue
            expected = (chk.operands[0] / chk.operands[1]) * 100.0
        else:
            failures.append(f"arithmetic[{idx}]: unsupported op '{chk.op}'")
            continue
        if abs(expected - chk.claimed_value) > chk.tolerance:
            failures.append(
                f"arithmetic[{idx}]: claimed {chk.claimed_value} != computed {expected:.4f} (tol {chk.tolerance})"
            )
    return failures


def verify_claim(
    claim: Claim,
    policy: VerificationPolicy,
    registry: dict[str, EntityRecord],
    reference_time: datetime,
    judge: Judge | None = None,
) -> VerificationResult:
    failures: list[str] = []
    failures.extend(check_provenance(claim, policy))
    failures.extend(check_freshness(claim, policy, reference_time))
    failures.extend(check_entity_identity(claim, registry))
    failures.extend(check_arithmetic(claim))

    # Deterministic checks always win: never invoke judge to pass failed/missing evidence.
    if failures:
        return VerificationResult(claim_id=claim.claim_id, passed=False, failures=failures)

    verdict = judge.evaluate(claim) if judge is not None else None
    if verdict is not None and not verdict.passed:
        failures.append(f"judge: {verdict.reason or 'rejected'}")
        return VerificationResult(claim_id=claim.claim_id, passed=False, failures=failures, judge_verdict=verdict)

    return VerificationResult(claim_id=claim.claim_id, passed=True, failures=[], judge_verdict=verdict)


def evaluate_ledger(
    claims: list[Claim],
    policy: VerificationPolicy,
    registry: dict[str, EntityRecord],
    reference_time: datetime,
    judge: Judge | None = None,
) -> list[VerificationResult]:
    return [verify_claim(c, policy, registry, reference_time, judge=judge) for c in claims]
