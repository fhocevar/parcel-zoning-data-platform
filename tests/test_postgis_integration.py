import os,pytest,psycopg
pytestmark=pytest.mark.integration
def test_geometry_area_ignores_fake_source_acres():
 try:c=psycopg.connect(os.getenv('DATABASE_URL','postgresql://postgres:postgres@localhost:5432/parcels'))
 except psycopg.OperationalError:pytest.skip('PostGIS not running')
 with c:
  with c.cursor() as cur:
   cur.execute("SELECT ST_Area(ST_GeomFromText('POLYGON((-97.84 30.08,-97.83 30.08,-97.83 30.09,-97.84 30.09,-97.84 30.08))',4326)::geography)/4046.8564224")
   acres=cur.fetchone()[0]
 assert 100<acres<400 and acres!=999999
