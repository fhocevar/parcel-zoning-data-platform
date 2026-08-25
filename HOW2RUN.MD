# How to Run

Quick guide to run the Parcel + Zoning Data Platform locally.

## Prerequisites

- Python 3.12+
- Docker / Docker Desktop
- Git

## 1. Clone the repository

```bash
git clone https://github.com/fhocevar/parcel-zoning-data-platform.git
cd parcel-zoning-data-platform
```

## 2. Create the virtual environment

### Windows PowerShell

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Linux / macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
```

## 3. Configure the environment

### Windows

```powershell
Copy-Item .env.example .env
```

### Linux / macOS

```bash
cp .env.example .env
```

The provided `.env.example` contains the configuration required to run the project.

## 4. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

## 5. Start PostgreSQL + PostGIS

```bash
docker compose up -d db
```

Check that the database is running:

```bash
docker compose ps
```

## 6. Initialize the database

```bash
python -m app.cli init-db
```

## 7. Load the data

```bash
python -m app.cli ingest-zoning
python -m app.cli ingest-parcels
python -m app.cli refresh-analysis
```

Alternatively, run the complete pipeline:

```bash
python -m app.cli all
```

The parcel ingestion may take a few minutes because it processes the complete public Hays County dataset.

## 8. Run the tests

```bash
pytest -q
```

Expected result:

```text
13 passed
```

## 9. Start the API

```bash
uvicorn app.main:app --reload
```

The API will be available at:

```text
http://127.0.0.1:8000
```

Swagger / OpenAPI documentation:

```text
http://127.0.0.1:8000/docs
```

## 10. Try the API

Health check:

```text
GET /health
```

Residential parcels larger than one acre:

```text
GET /parcels/residential?min_acres=1&limit=5
```

Statistics by area:

```text
GET /parcels/residential/stats?min_acres=1
```

Optional PostGIS nearby query:

```text
GET /parcels/nearby-average?lat=30.0852&lon=-97.8403&radius_m=1000
```

## Stop

Stop the API with `Ctrl+C`.

Stop PostgreSQL/PostGIS:

```bash
docker compose down
```

To remove the local database volume as well:

```bash
docker compose down -v
```

> `docker compose down -v` deletes the locally loaded database data.