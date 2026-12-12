# claim-ledger-eval

A clean-room, vendor-agnostic **deterministic claim verification engine** and synthetic sports evaluation suite.

## Core Design Principle

Deterministic code owns the verifiable facts; an optional semantic judge only scores nuance after hard checks pass:

1. **Provenance** — Every claim must cite at least one source from an allowlisted domain with a non-empty URL and evidence snippet.
2. **Freshness** — Evidence timestamps must fall within the configured TTL relative to the evaluation reference time (and never in the future beyond clock skew).
3. **Entity Identity** — Claimed subject IDs and canonical names must match the authoritative entity registry and the cited evidence.
4. **Arithmetic** — Totals, averages, ratios, and percentages (`sum`, `avg`, `pct`) are recomputed deterministically within explicit tolerance.
5. **Pluggable Semantic Judge (Fail-Closed)** — A semantic judge can flag unsupported phrasing, but **never overrides a deterministic failure or passes missing evidence**.

## Quick Start

Run the bundled synthetic sports evaluation suite:

```bash
python3 scripts/run_eval.py evals/synthetic_sports_eval.json
```

Run the unit test suite:

```bash
python3 -m unittest discover -s tests -v
```

## A name alone can match two players

At [Fantasy Chalk Talk](https://fantasychalktalk.com), we want to know which
Reid returned to practice before we recommend a lineup change. We accept a
registered alias like `M. Reid`, but we require the same `entity_id` on the
claim, its registry record and **each** citation.

For example, this citation identifies the player in the synthetic roster.

```json
{
  "source_url": "https://league.example.com/practice/week13",
  "published_at": "2026-12-06T10:30:00Z",
  "snippet": "Reid returned to practice.",
  "entity_id": "nfl:rb-204"
}
```

The last case in the sample suite (`claim-09`) leaves out the ID. The
verifier reports `identity[0]: missing evidence entity_id` before calling the
judge. If you have older ledgers, populate this field from the source record.
Leave a citation unidentified when the source is ambiguous so the claim fails
review.

## License

MIT — see [LICENSE](LICENSE).
