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

## Production Use

Originally built for [Fantasy Chalk Talk](https://fantasychalktalk.com) to deterministically audit sports research claims, dates, entities, and arithmetic before publication.

## License

MIT — see [LICENSE](LICENSE).
