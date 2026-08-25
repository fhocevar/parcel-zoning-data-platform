from fastapi import FastAPI,Query
from app.analysis import residential_parcels,residential_stats,nearby_average
from app.db import connect
app=FastAPI(title='Parcel + Zoning Data Product',version='0.1.0')
@app.get('/health')
def health():
 with connect() as c:
  with c.cursor() as cur:cur.execute('SELECT 1')
 return {'status':'ok'}
@app.get('/parcels/residential')
def parcels(min_acres:float=Query(1.0,gt=0),limit:int=Query(500,ge=1,le=5000)):
 x=residential_parcels(min_acres,limit); return {'min_acres':min_acres,'count':len(x),'items':x}
@app.get('/parcels/residential/stats')
def stats(min_acres:float=Query(1.0,gt=0)):
 return {'min_acres':min_acres,"grouping": "Hays County parcel hood_cd; missing values reported as UNSPECIFIED",'items':residential_stats(min_acres)}
@app.get('/parcels/nearby-average')
def nearby(lat:float=Query(...,ge=-90,le=90),lon:float=Query(...,ge=-180,le=180),radius_m:float=Query(1000,gt=0,le=50000)):
 return {'lat':lat,'lon':lon,'radius_m':radius_m,**nearby_average(lat,lon,radius_m)}
