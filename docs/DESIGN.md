# Design Document

## 1. Executive summary

This project is a deliberately small, production-shaped geospatial data product built under a 3-4 hour take-home constraint.

It ingests two real ArcGIS sources with different geographic scopes, normalizes them into PostgreSQL/PostGIS, safely supports replay, computes parcel lot size from geometry, relates parcels to zoning spatially, applies the supplied residential rule literally, and exposes both parcel-level and aggregate analytical results through a thin FastAPI API.

The design goal was not to maximize features. The goal was to make the important decisions explicit, testable, and easy to defend and extend in a final interview.

---

## 2. Scope

### In scope

- City of Buda zoning ingestion;
- Hays County parcel ingestion;
- ArcGIS pagination;
- source reconnaissance and explicit parcel-source selection;
- normalization into PostGIS;
- stable source identity;
- idempotent replay;
- raw source-property retention;
- geometry-derived lot acreage;
- spatial parcel-to-zoning assignment;
- residential filtering;
- count and median lot-size aggregation;
- FastAPI query surface;
- optional radius query using PostGIS;
- automated validation of key requirements.

### Intentionally out of scope

- React UI;
- authentication/authorization;
- production cloud deployment;
- workflow orchestrator;
- historical zoning/version warehouse;
- authoritative neighborhood boundary ingestion;
- source deletion/tombstone reconciliation;
- full geometry repair framework;
- production observability stack;
- distributed processing.

These are deliberate scope cuts, not forgotten requirements.

---

## 3. System decomposition

### 3.1 Source reconnaissance / discovery

Responsibilities:

- inspect ArcGIS metadata before committing to ingestion logic;
- confirm geometry type;
- confirm object ID field;
- inspect CRS metadata;
- inspect max page size;
- inspect candidate grouping fields;
- identify source fields that must not be trusted as canonical area;
- explicitly resolve the parcel layer supplied indirectly through the Hays County Hub.

The discovery step exists because choosing the wrong parcel layer is a correctness failure that no downstream code can fix.

### 3.2 ArcGIS client

Responsibilities:

- request FeatureServer data over HTTP;
- page through large layers;
- request all source attributes;
- request geometry;
- ask ArcGIS to return GeoJSON in EPSG:4326;
- fail visibly on upstream HTTP/service errors.

The client is intentionally source-agnostic. Business normalization lives elsewhere.

### 3.3 Source-specific normalization and ingestion

Responsibilities:

- determine stable source identity;
- normalize critical text fields;
- preserve raw source attributes in JSONB;
- convert geometry to WKB for PostGIS insertion;
- calculate a stable hash over source properties + geometry;
- batch source records;
- UPSERT using `(source_system, source_id)`;
- avoid rewriting unchanged rows;
- count invalid source records.

### 3.4 PostgreSQL/PostGIS storage

Responsibilities:

- store canonical parcel and zoning polygons;
- spatial indexing with GiST;
- relational uniqueness constraints;
- spatial intersection and overlap calculations;
- geodesic area calculation;
- median aggregation;
- distance queries.

### 3.5 Spatial assignment

Responsibilities:

- identify zoning polygons intersecting a parcel;
- calculate intersection area;
- rank candidate zones per parcel;
- select one deterministic assignment for this take-home.

### 3.6 Analytics

Responsibilities:

- find assigned residential parcels;
- compute acreage from geometry;
- enforce a minimum-acreage threshold;
- group results by the chosen area dimension;
- compute count and median lot acreage.

### 3.7 FastAPI

Responsibilities:

- expose health and analytical endpoints;
- validate simple query parameters;
- return a thin transport representation of the SQL result.

The API intentionally does not duplicate PostGIS business logic in Python.

### 3.8 Automated checks

Responsibilities:

- encode the residential classification rule;
- protect against using source acreage;
- verify the idempotency mechanism exists;
- verify source-field selection behavior;
- exercise geometry-derived area in PostGIS.

---

## 4. High-level architecture

```text
                 City of Buda ArcGIS
                    Zoning polygons
                          |
                          |
                          v
                   +---------------+
                   | ArcGIS client |
                   | pagination    |
                   | outSR = 4326  |
                   +-------+-------+
                           |
                           | normalize / hash / validate
                           v
                  +-------------------+
                  | zoning ingestion  |
                  +---------+---------+
                            |
                            |
                            v
+------------------+   +--------------------------+
| Hays County GIS  |   | PostgreSQL + PostGIS     |
| parcel polygons  |-->| parcels                  |
+--------+---------+   | zoning                   |
         |             | parcel_zoning_assignment |
         |             +-------------+------------+
         |                           |
         |                           | spatial join
         |                           | area / median
         v                           v
 +---------------+            +-------------+
 | ArcGIS client |            | explicit SQL|
 +-------+-------+            +------+------+ 
         |                           |
         | normalize / hash          |
         v                           v
 +------------------+             FastAPI
 | parcel ingestion |
 +------------------+                |
                                     v
                         /parcels/residential
                         /parcels/residential/stats
                         /parcels/nearby-average
```

---

## 5. Data model

### 5.1 `parcels`

Core fields:

- `id BIGSERIAL`: internal surrogate key;
- `source_system`: source namespace;
- `source_id`: stable ArcGIS source identity;
- `area_group`: selected reporting grouping (`hood_cd` for this source);
- `source_hash`: hash of source attributes + geometry;
- `source_properties JSONB`: raw source attributes for audit/debugging;
- `geom geometry(MultiPolygon, 4326)`: canonical geometry;
- `ingested_at`: last material change ingestion timestamp.

Constraint:

```sql
UNIQUE (source_system, source_id)
```

### 5.2 `zoning`

Core fields:

- internal surrogate ID;
- source identity;
- normalized zoning code;
- normalized zoning name;
- land-use text;
- materialized `is_residential` boolean;
- source hash;
- raw JSONB properties;
- canonical MultiPolygon geometry;
- ingestion timestamp.

### 5.3 `parcel_zoning_assignment`

Core fields:

- `parcel_id`;
- selected `zoning_id`;
- `overlap_sq_m`;
- `assigned_at`.

There is one selected zoning row per parcel in this assessment implementation.

---

## 6. Key decisions and rationale

### Decision 1: PostgreSQL + PostGIS

**Choice:** keep relational and spatial computation in PostGIS.

**Why:** the core problem is fundamentally spatial + relational. PostGIS provides spatial indexes, intersections, geodesic area, distance queries, and SQL aggregation in one inspectable system.

It also supports the interview requirement around strong PostgreSQL reasoning: the query plan can be inspected directly with `EXPLAIN (ANALYZE, BUFFERS)` instead of hiding behavior behind an ORM.

### Decision 2: store normalized geometry in EPSG:4326

Both sources advertise different projected CRSs. The ArcGIS client requests GeoJSON using:

```text
outSR=4326
```

This creates one consistent storage/interchange CRS.

For area, the design does not calculate planar area in longitude/latitude degrees. It casts geometry to PostGIS `geography`, which returns geodesic square meters.

### Decision 3: compute acreage from geometry only

Canonical lot acreage is:

```sql
ST_Area(parcel.geom::geography) / 4046.8564224
```

No source `legal_acreage`, `Acres`, or `Shape__Area` field participates in the business result.

This is both a requirement and an explicit automated contract.

### Decision 4: spatial relationship, not attribute-code relationship

The zoning and parcel feeds come from different systems and geographic scopes. There is no justified shared business key between them.

Therefore the relationship is spatial:

```sql
ST_Intersects(parcel.geom, zoning.geom)
```

### Decision 5: largest overlap wins when multiple zones intersect

A parcel can intersect multiple zoning polygons.

For the take-home, I select the zoning polygon with the largest geodesic intersection area:

```text
ROW_NUMBER()
PARTITION BY parcel
ORDER BY intersection area DESC
```

This is deterministic and testable, but explicitly provisional.

It is not presented as the authoritative zoning policy.

### Decision 6: literal residential-prefix rule

The supplied rule is encoded exactly:

```text
code starts with R
OR
name starts with Residential
```

That means some source values that sound residential semantically are still false under the supplied rule, such as:

```text
B2 / Suburban Residential
B2/R5
```

This is intentional. The ambiguity is documented for stakeholders rather than silently “corrected.”

### Decision 7: `hood_cd` as the provisional “by area” dimension

The brief gives neighborhood only as an example and does not define an authoritative grouping geography.

The live parcel source provides `hood_cd`, so the take-home uses that as the grouping dimension.

Blank/missing values are represented as:

```text
UNSPECIFIED
```

This dimension is not mixed with zoning code.

### Decision 8: hash-guarded UPSERT for replayability

Each source row is identified by:

```text
(source_system, source_id)
```

A deterministic hash tracks material changes.

The UPSERT updates only when:

```sql
current.source_hash IS DISTINCT FROM EXCLUDED.source_hash
```

This gives:

- safe replay;
- no duplicate logical records;
- corrected upstream rows update in place;
- unchanged rows are not rewritten.

### Decision 9: preserve raw source attributes in JSONB

Only product-critical fields are normalized into dedicated columns.

The complete source attributes are retained in `source_properties` for:

- auditability;
- debugging;
- later schema evolution;
- source comparison;
- data-quality investigation.

This avoids prematurely modeling dozens of source fields that are not part of the requested product.

### Decision 10: no frontend

A frontend would not materially reduce the major risks in this exercise.

The four-hour budget is better spent demonstrating:

- source reconnaissance;
- spatial correctness;
- PostgreSQL/PostGIS;
- replay behavior;
- ambiguity handling;
- automated validation.

The API is sufficient to prove the product works end to end.

---

## 7. Ingestion strategy

### 7.1 ArcGIS pagination

The parcel service advertises a max record count of 2,000.

The ingestion configuration therefore uses 2,000 records per source page.

The live parcel dataset contains 120,913 source features, which results in 61 processing batches.

### 7.2 Batch behavior

The pipeline:

```text
fetch page
  -> normalize rows
  -> reject missing ID/geometry
  -> hash rows
  -> UPSERT batch
  -> commit
  -> continue
```

The current implementation batches transaction boundaries and progress reporting. Inside the batch it executes parameterized UPSERTs per row. A future optimization could use `executemany`, prepared statements, `COPY` to staging + merge, or psycopg pipeline mode if ingestion throughput became a meaningful SLA.

This distinction is deliberate: I would not claim the current implementation is a true bulk insert when it is not.

### 7.3 Idempotency demonstrated against the live feed

First run:

```text
fetched           120,913
changed           120,912
skipped_invalid         1
batches                 61
duration            227.32s
```

Second run against the same live source:

```text
fetched           120,913
changed                 0
unchanged         120,912
skipped_invalid         1
batches                 61
duration            215.42s
```

This is a real operational check, not only a unit-test claim.

---

## 8. Data-quality behavior

### Missing geometry

One parcel (`OBJECTID 635`) arrived without geometry.

Current behavior:

```text
count + skip
```

Why:

- geometry is required for the product;
- fabricating geometry would be unsafe;
- automatic repair is not appropriate when geometry is absent entirely.

Future production options:

- quarantine table;
- alert;
- upstream remediation;
- retry on later source versions.

### Source acreage mismatch

The source has `legal_acreage`, but the product ignores it.

A live example:

```text
OBJECTID 1
source legal_acreage: 1.1180
geometry-derived:     1.1915 acres
```

This is useful evidence that geometry-derived area is actually being used.

### Extreme parcel sizes

The qualifying result set includes very large geometry-derived parcels, including one around 478.54 acres.

The system does not silently discard them.

Production behavior should first observe the distribution and then establish explicit anomaly thresholds with domain owners.

---

## 9. Spatial coverage and jurisdiction reasoning

The parcel source is county-wide. The zoning source is City of Buda only.

Observed coverage:

```text
total valid parcels       120,912
matched to Buda zoning      6,963
unmatched                 113,949
matched percentage           5.76%
```

This low percentage is expected because the source jurisdictions differ.

Unmatched parcels are not considered ingestion errors.

That distinction matters operationally: a data-quality dashboard should separately measure “valid parcel with no zoning coverage” versus “invalid parcel.”

---

## 10. Core analytical query

The analytical path is:

```text
parcel
 -> selected spatial zoning
 -> residential flag
 -> geometry-derived acreage
 -> minimum-acre threshold
 -> group by hood_cd
 -> count + median
```

The live run found:

```text
212 residential parcels > 1 acre
```

Representative aggregate results:

| area | parcel count | median lot acres |
|---|---:|---:|
| OXBW | 74 | 2.0008 |
| NONE | 53 | 3.2309 |
| 2ABS | 35 | 8.7328 |
| OAKF | 12 | 2.7879 |
| C-BUDA-NWX | 9 | 18.3514 |
| PERS | 6 | 2.5687 |
| UNSPECIFIED | 6 | 2.1225 |

Median is computed in PostgreSQL with:

```sql
percentile_cont(0.5) WITHIN GROUP (ORDER BY lot_acres)
```

---

## 11. API surface

### Health

```http
GET /health
```

Verified live response:

```json
{"status":"ok"}
```

### Residential parcels

```http
GET /parcels/residential?min_acres=1&limit=5
```

Returns assigned residential parcels with geometry-derived acreage.

### Aggregate stats

```http
GET /parcels/residential/stats?min_acres=1
```

Response explicitly declares the grouping choice:

```text
Hays County parcel hood_cd; missing values reported as UNSPECIFIED
```

### Stretch query

```http
GET /parcels/nearby-average?lat=...&lon=...&radius_m=1000
```

Implemented with `ST_DWithin` over PostGIS geography.

---

## 12. Indexing and performance reasoning

Current indexes include:

- GiST on parcel geometry;
- GiST on zoning geometry;
- B-tree on zoning residential flag;
- B-tree on parcel area grouping;
- B-tree on zoning assignment foreign key.

The spatial assignment is materialized into `parcel_zoning_assignment` so overlap ranking is not repeated on every API request.

If this moved to production, I would inspect:

```sql
EXPLAIN (ANALYZE, BUFFERS)
```

for:

- spatial index usage;
- row estimates vs actual rows;
- cost of `ST_Intersection`;
- sort/window cost for largest-overlap ranking;
- repeated geography casts;
- API query latency.

Only after seeing the plan would I consider:

- bounding-box prefiltering;
- geometry subdivision;
- incremental assignment;
- generated/materialized area columns;
- clustering;
- staging/COPY ingestion;
- partitioning.

---

## 13. Decisions deliberately deferred

### Authoritative “area” geography

Current: `hood_cd`.

Deferred question: should production use a true neighborhood polygon layer or another business geography?

### Mixed-use residential semantics

Current: literal prefix rule.

Deferred question: should codes containing a residential component count even when they do not begin with `R`?

### Parcels crossing zoning boundaries

Current: largest overlap.

Deferred question: centroid, majority overlap, any residential overlap, or split allocation?

### Source deletions

Current: replay handles insert/update but does not delete disappeared upstream rows.

Deferred question: does disappearance mean deletion, temporary omission, or source-version change?

### Invalid geometry repair

Current: skip missing geometry.

Deferred question: quarantine, `ST_MakeValid`, reject, or upstream correction?

### Historical state

Current: latest-state model.

Deferred question: do users need zoning effective dates and parcel history?

### Orchestration / SLA

Current: CLI-driven ingestion.

Deferred question: hourly, nightly, weekly, or event-driven refresh?

---

## 14. What I would add next in production

1. ingestion-run table with run ID, source version, counts and timings;
2. schema fingerprint + drift alerts;
3. data-quality metrics for invalid geometry, duplicates, unmatched zoning and acreage distribution;
4. structured logs and OpenTelemetry traces;
5. incremental extraction if ArcGIS edit metadata is reliable;
6. staging + bulk merge for faster ingestion;
7. source-deletion reconciliation;
8. explicit neighborhood boundary dataset if required;
9. CI with PostGIS integration tests;
10. deployment/IaC and secret management;
11. query-plan baselines for core PostGIS SQL;
12. API pagination and response-shape contracts.

---

## 15. Summary of defendable tradeoffs

The core design principle is to keep probabilistic or ambiguous decisions out of hidden implementation details.

The system makes uncertainty visible:

- source selection is explicit;
- residential semantics follow the supplied rule;
- “by area” is documented as provisional;
- zoning assignment is deterministic but explicitly provisional;
- invalid data is counted, not hidden;
- source acreage is preserved but not trusted;
- reruns are safe and empirically validated;
- jurisdiction mismatch is modeled as coverage, not failure.

That makes the project easier to explain, test, and extend live during the final interview.
