# AI-Assisted Development Process

## 1. Purpose

AI was used extensively in this take-home, but not as autocomplete and not as an authority.

The workflow was intentionally structured around the practices requested in the role:

```text
requirements
  -> written specification
  -> agent-assisted implementation
  -> automated harness
  -> live-data validation
  -> inspect failures / mismatches
  -> revise implementation and documentation
```

The objective was to use AI for speed while retaining deterministic engineering boundaries around correctness.

---

## 2. Spec-driven development

Before treating implementation as complete, the brief was converted into explicit acceptance criteria in:

```text
docs/SPEC.md
```

Examples of criteria encoded there include:

- zoning and parcel ingestion must use stable source identity;
- rerunning identical input must not create duplicates;
- corrected source rows must update the same logical record;
- the residential rule must match the wording of the brief;
- lot acreage must be computed from parcel geometry;
- source acreage must not participate in the canonical calculation;
- parcel/zoning relationship must be spatial;
- multiple-zone intersection behavior must be deterministic and documented;
- the core query must support a configurable acreage threshold;
- aggregate output must include count and median lot acreage.

This matters because the agent was not simply asked “build this application.” The implementation had a bounded contract that could be checked.

---

## 3. How AI was used

AI assisted with:

- decomposing a loosely specified geospatial/data-engineering problem;
- turning the brief into acceptance criteria;
- proposing a minimal module structure;
- scaffolding repetitive Python and SQL;
- identifying likely failure modes;
- reviewing ArcGIS pagination behavior;
- reviewing PostGIS area and spatial-join choices;
- generating first-pass tests;
- suggesting edge cases for the residential rule;
- reviewing idempotency strategy;
- reviewing documentation and interview-defense language.

AI was useful for breadth and speed, especially for generating candidate approaches and checking whether a requirement had been overlooked.

---

## 4. Decisions I retained ownership of

I did not delegate the following as “AI facts.” They were treated as engineering decisions that required source inspection, requirement interpretation, or explicit tradeoffs.

### 4.1 Parcel source selection

The brief provides a Hays County GIS Hub, not one exact parcel layer.

AI helped enumerate candidates, but the selected layer was confirmed based on live metadata and ownership:

```text
Title: Hays County Parcels
Owner: HaysCountyGIS
Layer: countygis.DBO.Parcels
```

I deliberately rejected the idea of silently selecting the first search result.

### 4.2 CRS and area strategy

The sources advertise different projected CRSs.

I chose to request source geometry as EPSG:4326 GeoJSON for normalized storage and to compute area with:

```sql
ST_Area(geom::geography)
```

rather than calculating planar area in degrees or trusting source acreage attributes.

### 4.3 Residential interpretation

The source contains semantically awkward values such as:

```text
B2 / Suburban Residential
B2/R5
```

The implementation follows the supplied prefix rule literally instead of allowing AI to infer a different domain rule.

### 4.4 Multi-zone parcel assignment

I chose largest overlap as a deterministic take-home assumption, while documenting that the business may instead require centroid, any overlap, majority overlap, or split allocation.

### 4.5 “By area” grouping

After inspecting the live parcel schema, I chose `hood_cd` as the closest available grouping to neighborhood.

I explicitly avoided mixing `hood_cd` and zoning code in the same output dimension.

### 4.6 Scope

I chose not to spend the time budget on a React UI. The risk in the assessment was data correctness, spatial logic, SQL, replay behavior, and ambiguity handling.

---

## 5. Automated harness

The code was not accepted based on visual review alone.

The repository contains automated checks that encode the specification.

### 5.1 Residential-rule test

Parameterized examples verify cases including:

```text
R1                       -> true
R-1                      -> true
RM                       -> true
Residential              -> true
Residential — Single... -> true
B2                       -> false
B2/R5                    -> false
null/null                -> false
```

This protects the exact business rule from accidental semantic reinterpretation.

### 5.2 Area contract test

The SQL contract test requires the analytical query to contain geometry-derived area logic and guards against the obvious shortcut of reading source acreage from JSONB.

The important failure mode is:

> An AI agent sees a convenient field named `Acres` or `legal_acreage`, uses it, and produces code that looks reasonable but violates the brief.

The test makes that implementation fail automated validation.

### 5.3 Idempotency contract

Tests require:

- stable source uniqueness;
- `ON CONFLICT` behavior;
- use of a source hash;
- update only when the hash changes.

### 5.4 PostGIS integration check

A PostGIS test calculates area from a known geometry independently of fake source acreage metadata.

### 5.5 Test result

The final test suite completed successfully:

```text
13 passed
```

The custom `integration` pytest marker is registered in `pyproject.toml` when tests are run from the project root.

---

## 6. Beyond unit tests: live evaluation of the implementation

This project is not itself an LLM feature, so a model-quality eval such as semantic scoring would be artificial here.

Instead, the agent-generated implementation was evaluated against the real public data and the written acceptance criteria.

I treated these live-data checks as an engineering eval harness for the implementation.

### Eval A: complete-source ingestion

Expected property:

```text
all valid source parcel features should load exactly once
```

Observed:

```text
source features:       120,913
valid loaded parcels:  120,912
invalid skipped:             1
```

The one rejected row was then traced to:

```text
OBJECTID 635 -> missing geometry
```

### Eval B: replay/idempotency

Expected property:

```text
reprocessing identical live source data changes zero stored rows
```

Observed second run:

```text
fetched:        120,913
changed:              0
unchanged:      120,912
skipped:              1
```

This validates the behavior against the full live dataset, not a toy fixture.

### Eval C: geometry-derived area

Expected property:

```text
canonical lot acreage must be independent of source legal_acreage
```

Observed example:

```text
OBJECTID 1
legal_acreage:        1.1180
geometry-derived:     1.1915
```

The difference demonstrates that the implementation is actually calculating area instead of echoing the source field.

### Eval D: geographic-scope sanity check

Expected property:

```text
county-wide parcels should not all match city-only zoning
```

Observed:

```text
valid parcels:     120,912
zoning matched:      6,963
zoning unmatched:  113,949
coverage:              5.76%
```

This is consistent with the known jurisdiction mismatch and acts as a useful sanity check against an accidentally broad or incorrect spatial join.

### Eval E: core product result

Expected property:

```text
return residential parcels > 1 acre and aggregate count + median by area
```

Observed:

```text
212 qualifying parcels
```

The API and direct SQL returned consistent area-grouped statistics.

---

## 7. Real failure / correction examples during development

The workflow included failures that were surfaced by executable checks rather than hidden.

### Example 1: packaging configuration

The initial editable install failed because setuptools discovered both `app` and `sql` as top-level packages.

The fix was to make package discovery explicit in `pyproject.toml`:

```toml
[tool.setuptools.packages.find]
where = ["."]
include = ["app*"]
exclude = ["tests*", "docs*", "sql*"]
```

### Example 2: test working-directory assumption

Running `pytest` from the parent directory exposed that path-based contract tests assumed the repository root as the current working directory.

Running from the project root produced the expected final result:

```text
13 passed
```

The incident is a reminder that harnesses themselves need portability review.

### Example 3: ambiguous area grouping

An earlier analytical version fell back from parcel grouping to zoning code when `area_group` was missing.

Live output then mixed values such as parcel `hood_cd` and zoning values like `R1`, `R2`, `R3` in one `area` dimension.

That was semantically inconsistent.

The implementation was revised to:

```sql
COALESCE(NULLIF(p.area_group, ''), 'UNSPECIFIED')
```

This is a good example of why checking real output matters even when tests are green.

---

## 8. Observability implemented in the take-home

The assessment implementation includes lightweight operational visibility rather than a full observability platform.

Parcel ingestion emits per-batch progress:

```text
batch number
fetched
changed
skipped
```

The final ingestion result returns:

```text
source
id_field
area_group_field
fetched
changed
unchanged
skipped_invalid
batches
duration_seconds
```

This was enough to diagnose and prove:

- one consistently invalid geometry;
- successful processing of the full source;
- zero-change idempotent replay;
- batch count and total duration.

This is intentionally lightweight and should not be confused with a complete production observability system.

---

## 9. Production observability I would add

### Ingestion run table

For each run:

```text
run_id
source_system
source_url
source_version / modified timestamp
started_at
finished_at
fetched
inserted
updated
unchanged
skipped
failed
schema_fingerprint
status
```

### Structured logs

Each run and batch would include:

- run ID;
- source;
- page offset;
- batch number;
- elapsed time;
- record counts;
- exception category;
- source record ID for quarantined rows.

### Metrics

I would publish:

- ingestion duration;
- fetched/changed/skipped records;
- invalid geometry count/rate;
- duplicate-key rate;
- zoning coverage percentage;
- acreage distribution and extreme-percentile shifts;
- API latency/error rate;
- spatial assignment duration;
- source freshness.

### Tracing

OpenTelemetry spans could cover:

```text
ArcGIS request
 -> page normalization
 -> database write
 -> spatial refresh
 -> API SQL query
```

### Alerts

Examples:

- parcel count changes beyond expected bounds;
- source schema fingerprint changes;
- invalid-geometry rate exceeds threshold;
- zoning coverage changes materially;
- ingestion fails or exceeds SLA;
- source modified date becomes stale;
- API p95 latency crosses threshold.

---

## 10. How I would describe the AI workflow in the final interview

A concise version:

> I used AI as an implementation partner, not as the source of truth. I first converted the brief into explicit acceptance criteria, then used the agent to scaffold code and challenge edge cases. I validated the result with automated tests and then with the full live datasets. One useful example is the area requirement: an agent could easily use the source `legal_acreage` field because it looks convenient, so I encoded a contract that requires `ST_Area` over geometry. I also reran all 120,913 source parcels to prove idempotency; the second run changed zero records. The live output exposed one semantic issue the tests did not: an early grouping fallback mixed neighborhood codes with zoning codes, so I corrected the model and documented the remaining stakeholder ambiguity.

That answer reflects the actual process used here and does not depend on claiming capabilities that were not implemented.

---

## 11. What I deliberately would not claim

I would not claim that this repository contains a sophisticated LLM evaluation platform or full distributed tracing system.

It does not.

What it does demonstrate is the engineering practice requested by the role:

- written specification before implementation;
- AI-assisted implementation bounded by requirements;
- deterministic automated harness;
- real-data evaluation of generated behavior;
- operational metrics sufficient to diagnose a bad source row and prove replay behavior;
- explicit documentation of decisions the AI should not make autonomously.

For an AI-native production feature, I would extend the same discipline with model/prompt versioning, golden evaluation datasets, regression scoring, trace capture, cost/latency metrics, and failure categorization.
