# Agent-Facing Implementation Spec

Acceptance criteria:
- AC1 ingest Buda zoning polygons with stable IDs, normalized attributes, raw properties and geometry.
- AC2 ingest a human-confirmed Hays parcel FeatureServer polygon layer.
- AC3 identical reruns create no duplicate logical records.
- AC4 corrected records with the same source ID update in place.
- AC5 residential iff normalized code starts `R` OR normalized name starts `Residential`.
- AC6 acreage comes only from parcel geometry; source acreage fields are forbidden as canonical area.
- AC7 parcel/zoning relation is spatial.
- AC8 if multiple zones intersect, choose largest overlap for this take-home and document it as provisional.
- AC9 return residential parcels with geometry-derived acreage greater than a supplied threshold (default 1).
- AC10 return count and median acreage grouped by selected area dimension.
- AC11 stretch: average geometry-derived lot size within radius of lat/lon using PostGIS.
- AC12 automated checks cover residential classification, geometry area contract, idempotency, field discovery, and PostGIS area.

Non-goals: polished UI, auth, distributed orchestration, historical warehouse, production cloud deployment.
