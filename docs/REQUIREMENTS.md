# Requirements and Stakeholder Questions

## Assumptions
- ArcGIS can return both polygon feeds as GeoJSON reprojected to EPSG:4326.
- Geography-based area is adequate for this product exercise; production cadastral accuracy would be validated with GIS stakeholders.
- A parcel may intersect multiple zones.
- Largest geodesic overlap selects one zone for the skeleton.
- `B2/R5` is not residential under the supplied literal rule.
- “Bigger than an acre” means strictly `> 1.0`.
- “By area” uses parcel neighborhood/subdivision/city when present; otherwise zoning code is a transparent fallback.

## Questions I would take back
1. **What exactly is “area”?** Neighborhood, subdivision, city, zoning district, census geography, or a business boundary? This can require another authoritative boundary dataset.
2. **How should parcels crossing zones be classified?** Any residential overlap, centroid, majority overlap, or split allocation? Results change materially.
3. **How should mixed-use `B2/R5` be treated?** Literal requirement says no; domain semantics may say partly residential.
4. **Which Hays parcel layer is authoritative?** The Hub can expose multiple products; silently selecting the wrong one is a correctness failure.
5. **What should happen to county parcels outside Buda zoning coverage?** Ignore, report as unmatched, or obtain other jurisdictions' zoning?
6. **How should invalid geometries be handled?** Reject/quarantine versus `ST_MakeValid`; automatic repair can alter topology.
7. **What do upstream deletions mean?** Hard delete, soft delete, history, or temporary feed omission?
8. **What freshness/SLA is required?** Drives incremental extraction and orchestration.
9. **What scale/latency is expected?** Drives materialization, partitioning, caching, and indexing choices.
10. **Is zoning temporal?** Current-only versus effective-at-date changes the model substantially.
