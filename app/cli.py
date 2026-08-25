import argparse,json
from app.config import get_settings
from app.db import run_sql_file
from app.discovery import discover_hays_parcel_services
from app.ingestion.arcgis import layer_metadata
from app.ingestion.zoning import ingest_zoning
from app.ingestion.parcels import ingest_parcels
from app.analysis import refresh_analysis
def main():
 p=argparse.ArgumentParser(); p.add_argument('command',choices=['init-db','inspect-zoning','discover-parcels','ingest-zoning','ingest-parcels','refresh-analysis','all']); a=p.parse_args(); s=get_settings()
 if a.command=='init-db':run_sql_file('sql/001_schema.sql');print('Database initialized')
 elif a.command=='inspect-zoning':
  m=layer_metadata(s.zoning_feature_url);print(json.dumps({'name':m.get('name'),'geometryType':m.get('geometryType'),'maxRecordCount':m.get('maxRecordCount'),'spatialReference':(m.get('extent') or {}).get('spatialReference'),'fields':[f.get('name') for f in m.get('fields',[])]},indent=2))
 elif a.command=='discover-parcels':print(json.dumps(discover_hays_parcel_services(),indent=2))
 elif a.command=='ingest-zoning':print(ingest_zoning(s.zoning_feature_url))
 elif a.command=='ingest-parcels':
  if not s.parcels_feature_url:raise SystemExit('Set PARCELS_FEATURE_URL in .env after discover-parcels')
  print(ingest_parcels(s.parcels_feature_url))
 elif a.command=='refresh-analysis':refresh_analysis();print('Spatial assignments refreshed')
 elif a.command=='all':
  if not s.parcels_feature_url:raise SystemExit('Set PARCELS_FEATURE_URL in .env first')
  run_sql_file('sql/001_schema.sql');print(ingest_zoning(s.zoning_feature_url));print(ingest_parcels(s.parcels_feature_url));refresh_analysis();print('done')
if __name__=='__main__':main()
