````markdown
# Parcel + Zoning Data Platform

A small geospatial data platform that ingests public parcel and zoning datasets, normalizes them into PostgreSQL/PostGIS, spatially relates parcels to zoning districts, computes parcel acreage directly from geometry, and exposes analytical queries through FastAPI.

This project was built as a time-boxed 3–4 hour take-home exercise. The goal was not UI polish, but rather to demonstrate data modeling, geospatial reasoning, ingestion design, idempotency, SQL/PostGIS usage, testing, requirement interpretation, and AI-assisted engineering practices.

---

## Problem

The exercise provides two independent public datasets:

- **Hays County Parcels**
- **City of Buda Zoning**

These datasets come from different sources and jurisdictions and do not share a reliable relational key.

The main business question is:

> Which residential parcels are larger than one acre?

The solution must also aggregate qualifying parcels into simple statistics by area, including count and median lot size.

A key requirement is that parcel acreage must be calculated from the parcel geometry rather than trusting acreage fields supplied by the source.

---

## What the system does

```text
Hays County Parcels                City of Buda Zoning
      ArcGIS                              ArcGIS
         |                                   |
         +---------------+-------------------+
                         |
                  ArcGIS ingestion
                  pagination + validation
                         |
                    normalization
                         |
                PostgreSQL + PostGIS
                         |
          +--------------+---------------+
          |                              |
    parcel geometry                zoning geometry
          |                              |
          +-------- spatial join --------+
                         |
             largest overlap assignment
                         |
                   SQL analytics
                         |
                     FastAPI
````

The platform:

* retrieves ArcGIS features with pagination;
* normalizes both sources into PostGIS;
* keeps stable source identities;
* uses hash-based change detection;
* safely supports reprocessing;
* calculates parcel size from geometry;
* spatially assigns parcels to zoning districts;
* applies the residential classification rule from the brief;
* returns residential parcels larger than a configurable acreage threshold;
* aggregates count and median lot size by parcel area code;
* exposes the results through a thin FastAPI layer.

---

## Technology

* Python
* FastAPI
* PostgreSQL 16
* PostGIS
* psycopg
* httpx
* Shapely
* pytest
* Docker Compose

The application deliberately keeps the analytical logic visible in SQL/PostGIS rather than hiding the core behavior behind an ORM.

---

## Data sources

### City of Buda zoning

Source:

```text
https://services6.arcgis.com/vXZW4vAaPRr14z2s/ArcGIS/rest/services/Zoning/FeatureServer/0
```

Observed characteristics:

```text
Layer:            Current_Zoning
Geometry:         Polygon
Object ID:        OBJECTID
Max page size:    2000
Source CRS:       EPSG:2277
```

Relevant fields include:

```text
Zoning_Category
Zoning_Description
Land_Use
Acres
```

The source acreage field is preserved only as source metadata. It is not used for canonical lot-size calculations.

### Hays County parcels

Confirmed public layer:

```text
https://services5.arcgis.com/bVphnK8rPe5MHUSr/arcgis/rest/services/Hays_County_Parcels/FeatureServer/0
```

Observed characteristics:

```text
Layer:            countygis.DBO.Parcels
Geometry:         Polygon
Object ID:        OBJECTID
Max page size:    2000
Source CRS:       EPSG:2278
Source features:  120,913
```

Relevant fields include:

```text
OBJECTID
prop_id
legal_acreage
hood_cd
city
geo_id
```

`legal_acreage` is explicitly not used as the authoritative area.

---

## Core design decisions

### 1. Spatial relationship instead of attribute join

The parcel and zoning datasets do not contain a reliable shared foreign key.

The relationship is therefore established using geometry:

```sql
ST_Intersects(parcel.geom, zoning.geom)
```

When a parcel intersects more than one zoning polygon, this implementation assigns the zoning polygon with the largest overlap area.

This is a deterministic take-home assumption, not a claim that it is the authoritative business rule.

Possible alternatives include:

* parcel centroid;
* any residential intersection;
* majority overlap;
* proportional allocation between zoning districts.

This would be clarified with stakeholders in production.

---

## Residential classification

The supplied rule is implemented literally:

A zoning district is residential when:

```text
zoning code begins with "R"
OR
zoning name begins with "Residential"
```

Examples:

```text
R1                         -> residential
R2                         -> residential
R3/R4                      -> residential
Residential Single Family  -> residential

B2                         -> non-residential
B2/R5                      -> non-residential
B2 / Suburban Residential  -> non-residential
```

The last two cases are intentionally documented because the semantic meaning of the data can differ from the exact prefix rule supplied in the brief.

---

## Parcel acreage

The project never uses `legal_acreage` or another source acreage field as the canonical value.

Area is calculated from geometry:

```sql
ST_Area(geom::geography) / 4046.8564224
```

`ST_Area(...::geography)` returns square meters.

```text
1 acre = 4046.8564224 m²
```

A real example from the source demonstrates why this matters:

```text
Parcel OBJECTID:      1
source legal_acreage: 1.118
computed acreage:     1.1915
```

The difference confirms that simply reusing the source acreage would not implement the requirement correctly.

---

## "By area" interpretation

The brief asks for statistics "by area" but does not define the reporting geography.

For the take-home, the parcel field:

```text
hood_cd
```

is used as the grouping dimension because it is the closest available source-level representation of a neighborhood/area grouping.

Missing values are reported as:

```text
UNSPECIFIED
```

This is explicitly treated as an assumption.

In a production implementation I would ask whether "area" means:

* neighborhood;
* subdivision;
* zoning district;
* census geography;
* city boundary;
* another business-defined geography.

---

## Data model

### parcels

Stores normalized parcel identity and geometry.

Important fields:

```text
source_system
source_id
area_group
source_hash
source_properties JSONB
geom MultiPolygon(4326)
ingested_at
```

### zoning

Stores normalized zoning information.

Important fields:

```text
source_system
source_id
zoning_code
zoning_name
land_use
is_residential
source_hash
source_properties JSONB
geom MultiPolygon(4326)
ingested_at
```

### parcel_zoning_assignment

Materializes the selected zoning assignment for each parcel.

```text
parcel_id
zoning_id
overlap_sq_m
assigned_at
```

---

## Idempotent ingestion

Each source record is identified by:

```text
source_system + source_id
```

A SHA-256 hash is calculated from the source attributes and geometry.

Conceptually:

```text
same source ID + same content
        ↓
same hash
        ↓
no database update

same source ID + changed content
        ↓
different hash
        ↓
UPDATE
```

The database also enforces:

```sql
UNIQUE (source_system, source_id)
```

### Real idempotency validation

First full parcel ingestion:

```text
fetched:          120,913
changed:          120,912
skipped_invalid:        1
batches:               61
```

Second full ingestion against the same live source:

```text
fetched:          120,913
changed:                0
unchanged:        120,912
skipped_invalid:        1
batches:               61
```

This demonstrates that normal reprocessing does not create duplicates or unnecessary updates.

---

## Data-quality behavior

One real parcel was rejected during ingestion:

```text
OBJECTID: 635
geometry: missing
```

The pipeline does not invent or repair missing geometry silently.

It records the row as skipped-invalid and continues processing the remaining dataset.

A production version would likely persist invalid rows into a quarantine table including:

```text
run_id
source_id
failure_reason
raw_payload
detected_at
```

---

## Spatial coverage

The parcel source covers Hays County, while the zoning source covers only the City of Buda.

The spatial assignment produced:

```text
Valid parcels:        120,912
Matched to zoning:      6,963
Unmatched parcels:    113,949
Matched percentage:      5.76%
```

The low match rate is expected and is not treated as a pipeline error.

It reflects the different geographic scopes of the two datasets.

---

## Core result

Using:

```text
residential zoning
AND
geometry-derived acreage > 1
```

the current source data produces:

```text
212 residential parcels larger than one acre
```

Example response:

```json
{
  "source_id": "59420",
  "area": "2ABS",
  "zoning_code": "R2",
  "zoning_name": "Suburban Residential",
  "lot_acres": 478.5434501022738
}
```

Large parcel values are not silently removed as outliers.

In production I would add distribution-based data-quality checks and investigate extreme values before deciding whether they represent bad geometry or valid large parcels.

---

## Aggregation

The statistics endpoint groups qualifying parcels by `hood_cd`.

For each area:

```sql
COUNT(*)

percentile_cont(0.5)
WITHIN GROUP (ORDER BY lot_acres)
```

produces:

```text
parcel count
median lot acreage
```

Example results:

```text
Area          Parcels    Median acres
-------------------------------------
OXBW               74          2.0008
NONE               53          3.2309
2ABS               35          8.7328
OAKF               12          2.7879
C-BUDA-NWX          9         18.3514
PERS                 6          2.5687
UNSPECIFIED          6          2.1225
```

Median is particularly useful here because parcel size contains significant high-end values.

---

## API

Start the service with:

```bash
uvicorn app.main:app --reload
```

Swagger/OpenAPI:

```text
http://127.0.0.1:8000/docs
```

### Health

```http
GET /health
```

Response:

```json
{
  "status": "ok"
}
```

### Residential parcels

```http
GET /parcels/residential?min_acres=1&limit=500
```

Returns residential parcels whose geometry-derived acreage exceeds the supplied threshold.

### Statistics

```http
GET /parcels/residential/stats?min_acres=1
```

Returns:

```text
area
parcel_count
median_lot_acres
```

### PostGIS stretch query

```http
GET /parcels/nearby-average?lat=30.0852&lon=-97.8403&radius_m=1000
```

Uses:

```sql
ST_DWithin(...)
```

to calculate average parcel acreage within a radius.

---

## Running locally

### 1. Create configuration

```bash
cp .env.example .env
```

On PowerShell:

```powershell
Copy-Item .env.example .env
```

Configure:

```env
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/parcels

ZONING_FEATURE_URL=https://services6.arcgis.com/vXZW4vAaPRr14z2s/ArcGIS/rest/services/Zoning/FeatureServer/0

PARCELS_FEATURE_URL=https://services5.arcgis.com/bVphnK8rPe5MHUSr/arcgis/rest/services/Hays_County_Parcels/FeatureServer/0

ARCGIS_PAGE_SIZE=2000
REQUEST_TIMEOUT_SECONDS=60
```

### 2. Start PostGIS

```bash
docker compose up -d db
```

Check:

```bash
docker compose ps
```

### 3. Create Python environment

```bash
python -m venv .venv
```

Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux/macOS:

```bash
source .venv/bin/activate
```

### 4. Install

```bash
pip install -e ".[dev]"
```

### 5. Initialize database

```bash
python -m app.cli init-db
```

### 6. Inspect sources

```bash
python -m app.cli inspect-zoning
python -m app.cli discover-parcels
```

### 7. Ingest

```bash
python -m app.cli ingest-zoning
python -m app.cli ingest-parcels
```

### 8. Build spatial assignments

```bash
python -m app.cli refresh-analysis
```

Or run the complete pipeline:

```bash
python -m app.cli all
```

### 9. Run tests

```bash
pytest -q
```

Current result:

```text
13 passed
```

### 10. Start API

```bash
uvicorn app.main:app --reload
```

---

## Testing strategy

The repository includes automated checks for:

* residential classification;
* geometry-derived acreage;
* protection against source acreage usage;
* stable source identity;
* idempotent UPSERT behavior;
* source field discovery;
* PostGIS geometry calculations.

One important test protects against a plausible AI-generated implementation error:

> An agent sees a source field named `legal_acreage` or `Acres` and uses it instead of computing area from geometry.

The harness explicitly verifies that the analytical SQL uses:

```sql
ST_Area(...)
```

over parcel geometry.

---

## AI-assisted development

AI was used as an implementation partner for:

* turning the brief into explicit acceptance criteria;
* architectural decomposition;
* scaffolding;
* SQL review;
* test generation;
* edge-case discovery;
* documentation review.

The implementation followed a spec-driven workflow:

```text
brief
  ↓
explicit specification
  ↓
implementation
  ↓
automated tests
  ↓
real-data validation
  ↓
investigation
  ↓
refinement
```

AI output was not accepted only because the code looked plausible.

Examples of real validation included:

* identifying the authoritative Hays County parcel layer;
* verifying CRS and ArcGIS metadata;
* identifying the missing geometry record;
* comparing source acreage to computed acreage;
* validating spatial coverage;
* executing a second full ingestion to prove idempotency.

See:

```text
docs/SPEC.md
docs/AI_PROCESS.md
```

for additional detail.

---

## Known limitations and deliberate deferrals

This is intentionally a time-boxed implementation.

Not included:

* frontend;
* authentication;
* production scheduler;
* temporal history;
* automated source-deletion reconciliation;
* quarantine table;
* full observability stack;
* production cloud deployment;
* authoritative neighborhood boundary layer;
* true bulk loading using PostgreSQL COPY.

The current parcel ingestion batches transaction boundaries and progress reporting, but still performs parameterized UPSERTs per row inside each batch.

For higher ingestion throughput, the next step would be:

```text
ArcGIS
  ↓
staging
  ↓
PostgreSQL COPY
  ↓
set-based MERGE / ON CONFLICT
```

---

## Production improvements

Given more time, I would add:

* structured ingestion-run records;
* run IDs and traceability;
* schema-drift detection;
* quarantine for invalid records;
* soft-delete/reconciliation semantics;
* OpenTelemetry traces;
* structured JSON logs;
* Prometheus/CloudWatch metrics;
* EXPLAIN ANALYZE performance validation;
* incremental spatial reassignment;
* true bulk loading through COPY;
* authoritative reporting-area boundaries;
* CI/CD;
* infrastructure as code.

---

## Documentation

Further technical reasoning is available in:

```text
docs/DESIGN.md
docs/REQUIREMENTS.md
docs/SPEC.md
docs/DECISIONS.md
docs/SOURCE_NOTES.md
docs/AI_PROCESS.md
docs/FINAL_INTERVIEW_NOTES.md
```

---

## Scope note

A React frontend was deliberately not implemented.

Within the assessment's 3–4 hour constraint, the highest-risk parts of the problem were:

* data correctness;
* heterogeneous geospatial sources;
* CRS handling;
* spatial relationships;
* geometry-derived measurements;
* SQL/PostGIS;
* idempotent ingestion;
* ambiguous requirements.

Those areas were prioritized over presentation-layer work.
