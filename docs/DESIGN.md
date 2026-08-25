# Design Document

## Decomposition
1. Source reconnaissance/discovery: inspect ArcGIS metadata and explicitly confirm the parcel layer.
2. ArcGIS client: HTTP, pagination, GeoJSON, output normalized to EPSG:4326.
3. Ingestion: normalize critical fields, preserve raw JSONB, hash, UPSERT.
4. PostGIS: canonical polygons, GiST indexes, geometry-derived area, spatial assignment.
5. Analytics: explicit SQL for parcel filter, median/count, radius query.
6. FastAPI: intentionally thin transport layer.
7. Tests: encode the brief and likely AI mistakes.

## Architecture
```text
Buda Zoning ArcGIS ----\
                       -> ArcGIS client -> normalize/validate -> hash+UPSERT -> PostGIS
Hays Parcels ArcGIS ---/                                            |
                                                          spatial assignment
                                                                  |
                                                            explicit SQL
                                                                  |
                                                               FastAPI
```

## Data model
`parcels`: source identity, optional area grouping, source hash, raw properties, MultiPolygon(4326), ingestion timestamp.

`zoning`: source identity, normalized code/name/land-use, residential boolean, source hash, raw properties, MultiPolygon(4326).

`parcel_zoning_assignment`: one deterministic selected zone per parcel plus overlap area.

## Key decisions
- **PostGIS owns spatial calculations:** queryable, indexed, inspectable with EXPLAIN ANALYZE.
- **Geometry-derived acres:** `ST_Area(geom::geography) / 4046.8564224`; no source acreage field participates.
- **Spatial join:** different jurisdictions/sources do not justify an attribute-code join.
- **Largest overlap wins:** deterministic take-home rule, explicitly provisional.
- **Literal residential rule:** `B2/R5` is false because it does not begin with R; surface the domain ambiguity instead of rewriting the requirement.
- **Hash-guarded UPSERT:** reruns do not duplicate; corrected upstream records update.
- **Raw JSONB retained:** traceability without over-modeling every source field.
- **No frontend:** not core to the four-hour assessment.

## Deferred on purpose
Authoritative meaning of “area”; mixed-use semantics; deletion/tombstone policy; invalid-geometry repair policy; historical zoning; scheduler/orchestrator; auth; cloud deployment; full observability stack; UI.

## Performance
GiST geometry indexes, B-tree filtering indexes, and materialized parcel-zone assignment avoid repeating expensive overlap ranking on each API call. In production I would run `EXPLAIN (ANALYZE, BUFFERS)` and inspect row estimates, spatial index usage, intersection cost, and query latency before adding complexity.
