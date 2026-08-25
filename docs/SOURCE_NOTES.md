# Source Reconnaissance

Verified Buda zoning metadata: polygon layer `Current_Zoning`, max record count 2000, advertised spatial reference WKID 102739 / latest WKID 2277, object ID `OBJECTID`, fields include `Zoning_Category`, `Zoning_Description`, `Land_Use`, and `Acres`, and the source advertises mixed-use `B2/R5`.

The source `Acres` field is retained only inside raw source properties and is never used as canonical parcel lot size.

The Hays brief supplies a Hub landing page rather than a concrete FeatureServer layer. `python -m app.cli discover-parcels` queries the ArcGIS public catalog; a human confirms the county-wide parcel polygon layer and captures it in `PARCELS_FEATURE_URL`. This is a deliberate correctness gate.
