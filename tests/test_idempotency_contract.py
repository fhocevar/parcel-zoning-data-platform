from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_stable_key_and_upsert():
    schema = (
        ROOT / "sql" / "001_schema.sql"
    ).read_text(encoding="utf-8").lower()

    compact = schema.replace(" ", "").replace("\n", "")

    assert "unique(source_system,source_id)" in compact

    parcel_code = (
        ROOT / "app" / "ingestion" / "parcels.py"
    ).read_text(encoding="utf-8").lower()

    zoning_code = (
        ROOT / "app" / "ingestion" / "zoning.py"
    ).read_text(encoding="utf-8").lower()

    for code in (parcel_code, zoning_code):
        assert "on conflict" in code
        assert "source_hash" in code