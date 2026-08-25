# Parcel + Zoning Data Product

Production-minded 3–4 hour take-home skeleton: Python + FastAPI + PostgreSQL/PostGIS + explicit SQL + pytest.

## Core behavior
- ArcGIS pagination and normalization.
- Idempotent hash-guarded UPSERTs.
- Parcel area computed from geometry only.
- Spatial parcel→zoning relationship.
- Literal residential rule: code starts `R` OR name starts `Residential`.
- Largest-overlap zoning assignment when a parcel intersects multiple zones (documented assumption).
- Residential parcels > 1 acre; count + median by area.
- Stretch: average lot size within 1 km.

## Run
```bash
cp .env.example .env
docker compose up -d db
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
python -m app.cli init-db
python -m app.cli inspect-zoning
python -m app.cli discover-parcels
```

The brief gives a Hays County Hub landing page rather than a concrete layer URL. Review the candidates printed by `discover-parcels`, confirm the county-wide parcel polygon FeatureServer layer, then set `PARCELS_FEATURE_URL` in `.env`.

```bash
python -m app.cli all
pytest -q
uvicorn app.main:app --reload
```

Endpoints:
- `GET /health`
- `GET /parcels/residential?min_acres=1`
- `GET /parcels/residential/stats?min_acres=1`
- `GET /parcels/nearby-average?lat=30.0852&lon=-97.8403&radius_m=1000`

## Why no frontend?
The time-boxed risk is data correctness, geospatial reasoning, SQL, ingestion and idempotency. React is deliberately deferred.

Read `docs/DESIGN.md`, `docs/REQUIREMENTS.md`, `docs/SPEC.md`, `docs/AI_PROCESS.md`, and `docs/FINAL_INTERVIEW_NOTES.md` before the final interview.
