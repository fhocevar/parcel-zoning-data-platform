from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_area_is_geometry_derived():
    sql = (
        ROOT / "sql" / "residential_parcels.sql"
    ).read_text(encoding="utf-8").lower()

    assert "st_area" in sql
    assert "geom::geography" in sql
    assert "source_properties->>'acres'" not in sql