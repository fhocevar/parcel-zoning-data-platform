from app.db import connect
def refresh_analysis():
 sql='''TRUNCATE parcel_zoning_assignment; INSERT INTO parcel_zoning_assignment(parcel_id,zoning_id,overlap_sq_m,assigned_at) SELECT parcel_id,zoning_id,overlap_sq_m,now() FROM (SELECT p.id parcel_id,z.id zoning_id,ST_Area(ST_Intersection(p.geom,z.geom)::geography) overlap_sq_m,ROW_NUMBER() OVER(PARTITION BY p.id ORDER BY ST_Area(ST_Intersection(p.geom,z.geom)::geography) DESC,z.id) rn FROM parcels p JOIN zoning z ON ST_Intersects(p.geom,z.geom)) x WHERE rn=1'''
 with connect() as c:
  with c.cursor() as cur:cur.execute(sql)
  c.commit()
def _rows(sql,args):
 with connect() as c:
  with c.cursor() as cur:
   cur.execute(sql,args); cols=[d.name for d in cur.description]; return [dict(zip(cols,r)) for r in cur.fetchall()]
def residential_parcels(min_acres,limit=500):
 return _rows('''SELECT p.source_id,COALESCE(NULLIF(p.area_group, ''), 'UNSPECIFIED') AS area,z.zoning_code,z.zoning_name,ST_Area(p.geom::geography)/4046.8564224 lot_acres FROM parcels p JOIN parcel_zoning_assignment a ON a.parcel_id=p.id JOIN zoning z ON z.id=a.zoning_id WHERE z.is_residential AND ST_Area(p.geom::geography)/4046.8564224>%s ORDER BY lot_acres DESC LIMIT %s''',(min_acres,limit))
def residential_stats(min_acres):
 return _rows('''WITH e AS(SELECT COALESCE(NULLIF(p.area_group, ''), 'UNSPECIFIED') AS area,ST_Area(p.geom::geography)/4046.8564224 lot_acres FROM parcels p JOIN parcel_zoning_assignment a ON a.parcel_id=p.id JOIN zoning z ON z.id=a.zoning_id WHERE z.is_residential AND ST_Area(p.geom::geography)/4046.8564224>%s) SELECT area,COUNT(*)::int parcel_count,percentile_cont(0.5) WITHIN GROUP(ORDER BY lot_acres) median_lot_acres FROM e GROUP BY area ORDER BY parcel_count DESC,area''',(min_acres,))
def nearby_average(lat,lon,radius):
 return _rows('''WITH pt AS(SELECT ST_SetSRID(ST_MakePoint(%s,%s),4326)::geography g) SELECT COUNT(*)::int parcel_count,AVG(ST_Area(p.geom::geography)/4046.8564224) average_lot_acres FROM parcels p,pt WHERE ST_DWithin(p.geom::geography,pt.g,%s)''',(lon,lat,radius))[0]
