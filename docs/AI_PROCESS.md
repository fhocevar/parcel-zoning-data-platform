# AI-Assisted Development Process

AI was used as an implementation partner for decomposing the brief, scaffolding repetitive code/SQL, brainstorming edge cases, and reviewing tests/documentation. It was not treated as the source of truth.

## Workflow
`brief -> explicit SPEC.md -> implementation -> automated tests/SQL checks -> inspect failures -> revise`

## Human-owned decisions
CRS/area strategy; literal residential interpretation; spatial relationship; provisional largest-overlap rule; idempotency strategy; explicit parcel-source verification; scope cut (no frontend).

## Harness/checks
- Parameterized tests encode the exact residential rule.
- A contract test requires `ST_Area` over parcel geometry and forbids the obvious source-acreage shortcut.
- Idempotency tests require stable uniqueness + `ON CONFLICT` + hash guard.
- A PostGIS integration test measures a known polygon independently of fake source metadata.

## Concrete plausible AI failure
An agent sees a convenient source field named `Acres` and uses it. The code looks plausible but violates the brief. The test suite encodes that requirement so this shortcut fails automated validation instead of relying on visual review.

## Production observability I would add
An ingestion-run table (run ID, source URL/version, fetched/changed/skipped counts, timings, schema fingerprint, failures), structured logs with correlation IDs, OpenTelemetry traces, metrics for data-quality anomalies/unmatched zoning/query latency, and alerts for feed/schema drift.
