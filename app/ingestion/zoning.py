import json
from app.db import connect
from app.domain import normalize_text,is_residential
from app.ingestion.arcgis import iter_geojson_features
from app.ingestion.common import geometry_wkb,stable_hash
def ingest_zoning(url):
    sql='''INSERT INTO zoning(source_system,source_id,zoning_code,zoning_name,land_use,is_residential,source_hash,source_properties,geom,ingested_at) VALUES('buda_arcgis',%(id)s,%(code)s,%(name)s,%(land)s,%(res)s,%(hash)s,%(props)s::jsonb,ST_Multi(ST_SetSRID(ST_GeomFromWKB(%(geom)s),4326)),now()) ON CONFLICT(source_system,source_id) DO UPDATE SET zoning_code=EXCLUDED.zoning_code,zoning_name=EXCLUDED.zoning_name,land_use=EXCLUDED.land_use,is_residential=EXCLUDED.is_residential,source_hash=EXCLUDED.source_hash,source_properties=EXCLUDED.source_properties,geom=EXCLUDED.geom,ingested_at=now() WHERE zoning.source_hash IS DISTINCT FROM EXCLUDED.source_hash'''
    changed=skipped=0
    with connect() as conn:
      with conn.cursor() as cur:
       for f in iter_geojson_features(url):
        p=f.get('properties') or {}; g=geometry_wkb(f.get('geometry')); sid=p.get('OBJECTID') or f.get('id')
        if sid is None or g is None: skipped+=1; continue
        code=normalize_text(p.get('Zoning_Category')); name=normalize_text(p.get('Zoning_Description'))
        cur.execute(sql,{'id':str(sid),'code':code,'name':name,'land':normalize_text(p.get('Land_Use')),'res':is_residential(code,name),'hash':stable_hash(p,f.get('geometry')),'props':json.dumps(p,default=str),'geom':g}); changed+=max(cur.rowcount,0)
      conn.commit()
    return {'changed':changed,'skipped_invalid':skipped}
