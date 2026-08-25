# Source Reconnaissance and Data Quality Notes

## Purpose

This document records the source reconnaissance performed before implementation and the concrete data-quality observations found while running the pipeline against the live public datasets. The intent is to make source assumptions explicit and reproducible rather than hiding them inside ingestion code.

---

## 1. City of Buda zoning source

### Source supplied by the brief

City of Buda ArcGIS FeatureServer layer:

```text
https://services6.arcgis.com/vXZW4vAaPRr14z2s/ArcGIS/rest/services/Zoning/FeatureServer/0
```

### Metadata verified before ingestion

The live layer reported:

- layer name: `Current_Zoning`
- geometry type: `esriGeometryPolygon`
- object ID field: `OBJECTID`
- maximum records per request: `2000`
- advertised source spatial reference:
  - WKID `102739`
  - latest WKID `2277`
- relevant attributes:
  - `Zoning_Category`
  - `Zoning_Description`
  - `Land_Use`
  - `Shape__Area`
  - `Shape__Length`
  - `Acres`

The ingestion client requests GeoJSON with `outSR=4326`, so both source feeds are normalized to EPSG:4326 before they are stored in PostGIS.

### Zoning rows loaded

The live ingestion loaded:

```text
126 zoning polygons
0 invalid zoning geometries skipped
```

### Important source ambiguity: residential semantics

The live data contains combinations that do not map cleanly to a semantic interpretation of “residential.” Examples observed include:

```text
B2     | Suburban Residential
B2/R5  | Arterial Business/
R2     | Suburban Residential
R3/R4  | 1&2 Family Residential
```

The assessment provides an explicit rule:

> Residential means any zoning district whose code or name begins with `R` or the word `Residential`.

I implemented that rule literally rather than attempting to infer domain intent.

Therefore:

- `R2` -> residential
- `R3/R4` -> residential
- `B2 / Suburban Residential` -> not residential under the supplied prefix rule
- `B2/R5` -> not residential under the supplied prefix rule

This is deliberate. It exposes a stakeholder question instead of silently replacing the requirement with a more intuitive semantic rule.

### Source acreage field

The zoning source exposes an `Acres` field. It is retained only inside `source_properties` for traceability. It is not used as canonical area anywhere in the analytical path.

The assessment explicitly says source-stated area values are unreliable, so geometry-derived area is the only accepted area measurement in the product.

---

## 2. Hays County parcels source

### Why source discovery was necessary

The brief supplies a Hays County GIS Hub landing page rather than one exact FeatureServer layer.

The project therefore includes:

```bash
python -m app.cli discover-parcels
```

This queries ArcGIS's public catalog and surfaces parcel-related candidates for inspection.

This was important because the search returned multiple plausible but materially different datasets, including old academic copies, Buda-only parcels, derivative layers, and parcel datasets owned by organizations other than Hays County.

The selected source was the candidate owned by `HaysCountyGIS`:

```text
Title: Hays County Parcels
Owner: HaysCountyGIS
Service description: Hays County Parcels: last updated March 2026
```

Concrete service:

```text
https://services5.arcgis.com/bVphnK8rPe5MHUSr/arcgis/rest/services/Hays_County_Parcels/FeatureServer/0
```

### Metadata verified before ingestion

The live layer reported:

- layer name: `countygis.DBO.Parcels`
- geometry type: `esriGeometryPolygon`
- object ID field: `OBJECTID`
- maximum records per request: `2000`
- advertised source spatial reference:
  - WKID `102740`
  - latest WKID `2278`
- live feature count: `120,913`

Relevant fields include:

```text
OBJECTID
prop_id_text
prop_id
owner_tax_yr
legal_acreage
hood_cd
school
city
county
legal_desc
map_id
geo_id
situs_city
Shape__Area
Shape__Length
```

### Decision: `hood_cd` as the take-home “area” grouping

The assessment intentionally leaves “by area” ambiguous and only gives neighborhood as an example.

The parcel source exposes `hood_cd`, which is the closest available source-level grouping to a neighborhood/area dimension. For this take-home, I therefore use:

```text
area = hood_cd
```

Missing/blank values are reported as:

```text
UNSPECIFIED
```

I deliberately do not mix zoning codes into the same grouping dimension.

This is a provisional reporting decision, not a claim that `hood_cd` is the authoritative business geography.

### Stakeholder question

Before production I would ask:

> What is the authoritative geography behind “by area”: Hays CAD neighborhood code, subdivision, municipal neighborhood boundaries, census geography, zoning district, or another business-defined polygon layer?

The answer affects the schema, joins, and whether another boundary dataset must be ingested.

---

## 3. Live ingestion results

### First parcel ingestion

The first full live run produced:

```text
fetched:          120,913
changed:          120,912
unchanged:              0
skipped_invalid:         1
batches:                61
duration_seconds:   227.32
```

The pipeline used batches of 2,000 source features, aligned with the ArcGIS layer's advertised `maxRecordCount`.

### Invalid source record

The one rejected source record was:

```text
OBJECTID: 635
geometry: missing
```

The pipeline did not fabricate or auto-repair geometry. It counted and skipped the record explicitly.

That behavior is intentional for the assessment. In production, invalid geometry handling would be a stakeholder/data-governance decision: reject, quarantine, attempt `ST_MakeValid`, or request upstream correction.

### Second parcel ingestion: idempotency validation

The same live feed was immediately reprocessed without clearing the database.

Result:

```text
fetched:          120,913
changed:                0
unchanged:        120,912
skipped_invalid:         1
batches:                61
duration_seconds:   215.42
```

This is the most important operational validation of the ingestion design: rerunning the full live source does not duplicate logical records and does not rewrite unchanged rows.

The behavior comes from:

```text
UNIQUE(source_system, source_id)
+ source_hash
+ INSERT ... ON CONFLICT ... DO UPDATE
+ update only when source_hash IS DISTINCT
```

---

## 4. Geometry-derived acreage validation

The parcel source contains a field named `legal_acreage`, but the assessment explicitly says not to use stated area values.

The product computes acreage from parcel geometry using PostGIS:

```sql
ST_Area(geom::geography) / 4046.8564224
```

A live comparison demonstrates why the two concepts must remain separate.

Example:

```text
OBJECTID:        1
source acreage:  1.1180
computed acreage:1.1915
```

Other sampled records were often close but not necessarily identical:

```text
source_id | source_acres | computed_acres
1         | 1.1180       | 1.1915
2         | 1.6154       | 1.6139
3         | 0.2103       | 0.2099
4         | 0.1195       | 0.1196
5         | 0.1115       | 0.1116
```

The point is not that the source field is always wrong; the point is that it is not authoritative for this requirement.

---

## 5. Jurisdiction mismatch and spatial coverage

The parcel feed covers Hays County. The zoning feed covers the City of Buda.

After spatial assignment:

```text
total valid parcels:      120,912
parcels matched to zoning:  6,963
unmatched parcels:         113,949
matched percentage:          5.76%
```

The large unmatched population is therefore expected and is not treated as an ingestion failure.

This is a core modeling point: the two datasets have different geographic scopes. A county parcel outside Buda is still a valid parcel even though this zoning source cannot classify it.

A production system should expose this distinction in data-quality metrics rather than labeling unmatched records as corrupt.

---

## 6. Core analytical result

Using the supplied residential-prefix rule, the largest-overlap zoning assignment, and parcel geometry-derived acreage, the system found:

```text
212 residential parcels larger than 1 acre
```

The aggregate result is grouped by `hood_cd`.

Examples from the live result set:

| area | parcel count | median lot acres |
|---|---:|---:|
| OXBW | 74 | 2.0008 |
| NONE | 53 | 3.2309 |
| 2ABS | 35 | 8.7328 |
| OAKF | 12 | 2.7879 |
| C-BUDA-NWX | 9 | 18.3514 |
| PERS | 6 | 2.5687 |
| UNSPECIFIED | 6 | 2.1225 |
| C-BUDA-WGO | 3 | 1.9901 |
| CIMR | 3 | 1.0219 |
| C-SHA-EOUT | 2 | 17.8424 |

The result includes some very large parcels. For example, one qualifying parcel is approximately `478.54` acres by geometry.

I did not silently remove such records. A production pipeline would add distribution-based quality checks and investigate extreme outliers before deciding whether they are valid large parcels, multipart artifacts, or source-quality issues.

---

## 7. Source risks I would monitor in production

1. schema drift: renamed or removed ArcGIS fields;
2. source-layer replacement behind a Hub item;
3. changed object-ID semantics;
4. null/invalid geometry rate;
5. dramatic shifts in parcel count;
6. dramatic shifts in area distribution;
7. zoning polygons that become invalid or overlap unexpectedly;
8. sudden changes in unmatched parcel/zoning percentage;
9. stale source update timestamps;
10. mixed-use codes whose business interpretation differs from the supplied prefix rule.

These would become explicit data-quality metrics and alerts rather than manual observations.
