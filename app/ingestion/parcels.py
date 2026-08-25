from __future__ import annotations

import json
import time

from psycopg.types.json import Jsonb

from app.db import connect
from app.domain import normalize_text
from app.ingestion.arcgis import iter_geojson_features, layer_metadata
from app.ingestion.common import geometry_wkb, stable_hash


ID_CANDIDATES = (
    "OBJECTID",
    "ObjectID",
    "objectid",
    "FID",
    "fid",
    "PROP_ID",
    "PropertyID",
    "PROPERTYID",
    "PARCEL_ID",
    "PARCELID",
    "QuickRefID",
    "QUICKREFID",
    "GEO_ID",
    "GEOID",
)

AREA_GROUP_CANDIDATES = (
    "hood_cd",
    "HOOD_CD",
    "NEIGHBORHOOD",
    "Neighborhood",
    "neighborhood",
    "NBHD",
    "NBHD_CD",
    "SUBDIVISION",
    "Subdivision",
    "subdivision",
    "CITY",
    "City",
    "city",
)


def choose_field(
    field_names: list[str],
    candidates: tuple[str, ...],
) -> str | None:
    exact = {field: field for field in field_names}
    lower = {field.lower(): field for field in field_names}

    for candidate in candidates:
        if candidate in exact:
            return exact[candidate]

        if candidate.lower() in lower:
            return lower[candidate.lower()]

    return None


def ingest_parcels(
    layer_url: str,
    batch_size: int = 2000,
) -> dict:
    started_at = time.perf_counter()

    metadata = layer_metadata(layer_url)

    fields = [
        field["name"]
        for field in metadata.get("fields", [])
    ]

    id_field = (
        metadata.get("objectIdField")
        or choose_field(fields, ID_CANDIDATES)
    )

    group_field = choose_field(
        fields,
        AREA_GROUP_CANDIDATES,
    )

    if not id_field:
        raise RuntimeError(
            "Could not identify a stable parcel source ID field."
        )

    sql = """
    INSERT INTO parcels (
        source_system,
        source_id,
        area_group,
        source_hash,
        source_properties,
        geom,
        ingested_at
    )
    VALUES (
        'hays_arcgis',
        %(source_id)s,
        %(area_group)s,
        %(source_hash)s,
        %(source_properties)s,
        ST_Multi(
            ST_SetSRID(
                ST_GeomFromWKB(%(geom)s),
                4326
            )
        ),
        now()
    )
    ON CONFLICT (source_system, source_id)
    DO UPDATE SET
        area_group = EXCLUDED.area_group,
        source_hash = EXCLUDED.source_hash,
        source_properties = EXCLUDED.source_properties,
        geom = EXCLUDED.geom,
        ingested_at = now()
    WHERE parcels.source_hash
          IS DISTINCT FROM EXCLUDED.source_hash
    """

    fetched = 0
    changed = 0
    skipped_invalid = 0
    batches = 0

    batch: list[dict] = []

    def flush_batch(conn, rows: list[dict]) -> int:
        if not rows:
            return 0

        local_changed = 0

        with conn.cursor() as cur:
            for params in rows:
                cur.execute(sql, params)
                local_changed += max(cur.rowcount, 0)

        conn.commit()

        return local_changed

    with connect() as conn:
        for feature in iter_geojson_features(layer_url):
            fetched += 1

            properties = feature.get("properties") or {}
            geometry = feature.get("geometry")

            geom = geometry_wkb(geometry)

            source_id = properties.get(id_field)

            if source_id is None or geom is None:
                skipped_invalid += 1
                continue

            batch.append(
                {
                    "source_id": str(source_id),
                    "area_group": (
                        normalize_text(
                            properties.get(group_field)
                        )
                        if group_field
                        else None
                    ),
                    "source_hash": stable_hash(
                        properties,
                        geometry,
                    ),
                    "source_properties": Jsonb(properties),
                    "geom": geom,
                }
            )

            if len(batch) >= batch_size:
                changed += flush_batch(conn, batch)
                batches += 1

                print(
                    f"[batch {batches}] "
                    f"fetched={fetched} "
                    f"changed={changed} "
                    f"skipped={skipped_invalid}"
                )

                batch.clear()

        if batch:
            changed += flush_batch(conn, batch)
            batches += 1

            print(
                f"[batch {batches}] "
                f"fetched={fetched} "
                f"changed={changed} "
                f"skipped={skipped_invalid}"
            )

    duration_seconds = round(
        time.perf_counter() - started_at,
        2,
    )

    unchanged = fetched - changed - skipped_invalid

    return {
        "source": layer_url,
        "id_field": id_field,
        "area_group_field": group_field,
        "fetched": fetched,
        "changed": changed,
        "unchanged": unchanged,
        "skipped_invalid": skipped_invalid,
        "batches": batches,
        "duration_seconds": duration_seconds,
    }