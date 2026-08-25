from app.ingestion.parcels import choose_field,ID_CANDIDATES,AREA_GROUP_CANDIDATES
def test_id_field():assert choose_field(['objectid','NAME'],ID_CANDIDATES)=='objectid'
def test_group_field():assert choose_field(['OBJECTID','Neighborhood','Subdivision'],AREA_GROUP_CANDIDATES)=='Neighborhood'
