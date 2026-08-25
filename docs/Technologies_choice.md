# Technology Choices

The stack was intentionally kept small and production-oriented. The goal was not to maximize the number of technologies, but to choose the smallest set that directly addressed the main risks of the exercise: heterogeneous geospatial data, reliable ingestion, spatial relationships, SQL analytics, idempotent reprocessing, and automated validation.

## Python

Python was chosen as the primary application and data-engineering language because it is well suited to both API development and data ingestion workflows.

It provides a strong ecosystem for:

* HTTP data ingestion;
* geospatial processing;
* data validation;
* PostgreSQL integration;
* automated testing;
* scripting and operational tooling.

Using Python also allowed the ingestion and API layers to live in the same codebase without introducing unnecessary language boundaries.

### Why not Node.js for the ingestion layer?

Node.js would also be a valid choice for HTTP-heavy ingestion and API development, especially because the broader role uses Node.js.

For this exercise, however, Python provided a more direct fit for data-pipeline and geospatial work through its ecosystem and reduced implementation overhead within the time budget.

The architecture does not depend on Python-specific business logic, so a Node.js service could be introduced later without changing the database or spatial model.

---

## FastAPI

FastAPI was used to expose the analytical capabilities through a thin HTTP layer.

It was selected because it provides:

* lightweight API development;
* automatic OpenAPI documentation;
* request validation;
* type-driven endpoint definitions;
* minimal boilerplate;
* straightforward integration with Python data services.

The API layer is intentionally thin. The most important business and geospatial logic remains in PostgreSQL/PostGIS rather than inside HTTP route handlers.

### Why not Django?

Django would have added a much larger application framework, ORM conventions, administration features, and project structure that were not required for this exercise.

The problem is primarily a data-platform and geospatial-query problem rather than a traditional CRUD web application.

FastAPI therefore provided a smaller and more appropriate surface area.

### Why not Flask?

Flask would also work, but FastAPI provides built-in validation and OpenAPI support with less additional setup.

---

## PostgreSQL 16

PostgreSQL is the primary persistence and analytical database.

It was chosen because the project requires:

* relational modeling;
* constraints and uniqueness guarantees;
* transactional ingestion;
* complex SQL;
* aggregation;
* median calculations;
* indexing;
* query-plan inspection;
* geospatial extension support through PostGIS.

The core analytical requirement is naturally relational:

```text
parcel
  -> assigned zoning
  -> residential classification
  -> geometry-derived acreage
  -> grouping
  -> count and median
```

Keeping this logic close to the data makes it easy to inspect, test, and optimize.

### Why not a document database?

A document database such as MongoDB could store the raw ArcGIS payloads, but the main problem requires spatial joins, relational assignments, aggregations, constraints, and SQL-style analysis.

PostgreSQL is a better fit for those access patterns.

### Why not SQLite?

SQLite would simplify local setup, but it would not demonstrate the production-grade spatial capabilities, indexing, concurrency, query planning, and PostGIS functionality that are central to this assessment.

---

## PostGIS

PostGIS is the most important specialized technology in the project.

The two datasets do not share a reliable relational key.

A Hays County parcel cannot simply be joined to a City of Buda zoning record using something like:

```sql
parcel.zoning_id = zoning.id
```

Instead, their relationship must be derived from geometry.

PostGIS provides the primitives required for this:

```sql
ST_Intersects(...)
ST_Intersection(...)
ST_Area(...)
ST_DWithin(...)
```

It also provides spatial GiST indexes, which allow the database to avoid naïvely comparing every parcel with every zoning polygon.

PostGIS is therefore not an incidental library choice; it is what makes the core data model possible.

### Why not perform the spatial join entirely in Python?

Libraries such as Shapely or GeoPandas could perform the spatial analysis in memory.

That approach would be reasonable for exploratory analysis, but less appropriate for a reusable data product with more than 120,000 parcel geometries.

Using PostGIS keeps the spatial operations:

* indexed;
* persistent;
* queryable;
* close to the data;
* easier to analyze with `EXPLAIN ANALYZE`;
* reusable by API queries and future services.

---

## psycopg

`psycopg` is used as the PostgreSQL driver.

The project intentionally uses explicit SQL for the important ingestion and analytical operations.

That makes behavior such as:

```sql
ON CONFLICT
ST_Intersects
ST_Area
percentile_cont
```

visible and directly reviewable.

This was important because strong PostgreSQL and SQL reasoning are part of the exercise.

### Why not hide everything behind an ORM?

An ORM could reduce boilerplate for basic CRUD operations, but it would provide little value for the most important parts of this system.

The interesting logic is already naturally expressed in SQL and PostGIS.

Using explicit SQL also makes it easier to discuss:

* indexes;
* execution plans;
* query shape;
* join strategy;
* spatial predicates;
* aggregation behavior.

An ORM could still be introduced for conventional application entities if the system grew, but it is deliberately not the center of this implementation.

---

## httpx

`httpx` is used for communication with the ArcGIS REST APIs.

It provides:

* modern Python HTTP client behavior;
* timeout support;
* query parameters;
* clear error handling;
* synchronous and asynchronous APIs;
* straightforward testing.

The ingestion layer uses it to retrieve:

* ArcGIS service metadata;
* paginated feature data;
* GeoJSON responses.

### Why not `requests`?

`requests` would also work.

`httpx` was preferred because it offers a modern interface and leaves an easy path toward asynchronous I/O if source concurrency becomes useful later.

For the current implementation, the choice is not architectural; both libraries would be valid.

---

## Shapely

Shapely is used at the ingestion boundary to validate and convert incoming GeoJSON geometry into a format suitable for PostgreSQL/PostGIS.

Its role is intentionally limited.

The system does not use Shapely as the primary spatial analytics engine.

That separation is important:

```text
Shapely
-> ingestion-side geometry conversion

PostGIS
-> persistent spatial computation and analytics
```

### Why not GeoPandas?

GeoPandas is excellent for exploratory GIS analysis, notebooks, and batch transformations.

For this exercise it would introduce a heavier dataframe-oriented abstraction where the core product is actually database-driven.

PostGIS already owns the spatial joins and analytical queries, so GeoPandas was unnecessary.

---

## pytest

`pytest` is used as the automated validation harness.

This was particularly important because the development process included AI-assisted implementation.

The project therefore needed executable checks that could detect plausible but incorrect code.

Examples include tests that verify:

* the residential rule is implemented exactly as specified;
* acreage comes from geometry;
* source acreage fields are not used;
* stable source keys exist;
* ingestion uses idempotent UPSERT behavior;
* PostGIS geometry calculations behave as expected.

The tests are not only regression protection; they act as an executable form of the specification.

### Why not rely on manual inspection?

Manual review is useful for architecture and code quality, but it is not sufficient for repeatedly validating behavior.

A generated implementation can look plausible while violating a requirement.

For example, an AI agent could reasonably see a source field called `legal_acreage` and use it instead of calculating area from geometry.

The automated harness prevents that class of mistake.

---

## Docker Compose

Docker Compose is used to provide a reproducible local PostgreSQL/PostGIS environment.

It allows the project to start the exact database dependency with:

```bash
docker compose up -d db
```

without requiring a developer to manually install and configure PostgreSQL and PostGIS.

It also makes the local environment closer to how the system would run in a containerized production platform.

### Why not Kubernetes?

Kubernetes would be excessive for a 3–4 hour take-home.

The exercise requires demonstrating the data architecture and implementation, not production cluster orchestration.

Docker Compose provides the required reproducibility with far less operational overhead.

### Why not a managed cloud database?

A managed PostgreSQL/PostGIS service would make sense in production, for example Amazon RDS for PostgreSQL.

For a local assessment, requiring cloud credentials and infrastructure would make the project harder to run without improving the evaluation of the core engineering decisions.

---

## Why this architecture

The architecture follows the shape of the problem rather than a preferred framework.

```text
Public ArcGIS sources
        |
        v
HTTP ingestion
        |
        v
validation + normalization
        |
        v
PostgreSQL / PostGIS
        |
        +--> spatial assignment
        |
        +--> geometry-derived acreage
        |
        +--> aggregation
        |
        v
thin FastAPI layer
```

The database is the center of the architecture because the core problem is fundamentally:

* relational;
* analytical;
* geospatial.

The API is a delivery mechanism, not the source of business truth.

This keeps the system easy to reason about and avoids duplicating spatial logic between application code and database queries.

---

## Alternatives deliberately not used

Several technologies could have been added, but were intentionally deferred.

### React

A React frontend was not built because the assessment's highest-risk areas were data correctness, spatial reasoning, ingestion, SQL, and idempotency.

A UI would have consumed a significant portion of the time budget without proving those capabilities.

### Airflow or Dagster

An orchestrator would make sense if the ingestion were scheduled, had multiple dependent pipelines, retry policies, backfills, and operational SLAs.

For a single time-boxed pipeline, a CLI is sufficient.

The current ingestion functions are structured so they could later become Airflow or Dagster tasks.

### Terraform or AWS CDK

Infrastructure as code would be appropriate for a production deployment.

It was not necessary to demonstrate the core product behavior locally.

A production version could reasonably use:

```text
AWS
├── ECS / EKS / Lambda depending on workload
├── RDS PostgreSQL + PostGIS
├── CloudWatch
├── S3 for source snapshots
└── Terraform or CDK
```

### Redis

There is currently no demonstrated caching bottleneck.

Adding Redis before measuring query performance would be premature optimization.

### Kafka

The data sources are batch-oriented ArcGIS feeds rather than event streams.

Introducing Kafka would add operational complexity without solving a current requirement.

---

## Design principle

The overall principle was:

> Choose technology because the problem requires it, not because it is available.

PostGIS is present because the relationship between datasets is spatial.

PostgreSQL is present because the product is relational and analytical.

Python is present because the ingestion workflow benefits from its data ecosystem.

FastAPI is present because the result needs a small API surface.

pytest is present because correctness needs to be executable.

Docker Compose is present because the environment needs to be reproducible.

Everything else was deliberately kept out until there is a requirement that justifies it.
