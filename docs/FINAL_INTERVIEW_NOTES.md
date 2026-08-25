# Final Interview Notes

**Architecture:** “I kept it deliberately small: two ArcGIS feeds, one paginated client, normalized PostGIS storage, idempotent hash-guarded upserts, a materialized spatial assignment, explicit SQL analytics, and a thin API.”

**Area:** “I never use source acreage. I normalize geometry to 4326 and use PostGIS geography to get square meters, then convert to acres. For cadastral-grade production accuracy I would validate the agreed projected CRS with GIS stakeholders.”

**Multiple zones:** “Largest overlap is deterministic, not a claim about business truth. I would ask whether they want centroid, any residential overlap, majority overlap, or split allocation.”

**B2/R5:** “I followed the supplied rule literally, so it is false. I called out the conflict rather than silently changing the requirement.”

**Reruns:** “Stable source key prevents duplicates. A hash guard skips unchanged rows; corrected source data updates the same logical row.”

**Deletes:** “I deliberately did not guess deletion semantics. I would add run-level reconciliation and tombstones after confirming what disappearance from the source means.”

**No React:** “The four-hour risk is data correctness, spatial SQL, ingestion and idempotency. A UI would be polish at the expense of the explicit requirements.”

**Likely live extensions:** mixed-use classification; >50% residential overlap; authoritative neighborhood boundary layer; incremental ingestion; invalid geometry quarantine; pagination; temporal zoning; EXPLAIN ANALYZE optimization.
