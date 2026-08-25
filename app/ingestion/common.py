import hashlib,json
from shapely.geometry import shape
from shapely import to_wkb
def stable_hash(props,geom):
    return hashlib.sha256(json.dumps({"properties":props,"geometry":geom},sort_keys=True,separators=(",",":"),default=str).encode()).hexdigest()
def geometry_wkb(geom):
    if not geom:return None
    g=shape(geom)
    return None if g.is_empty else to_wkb(g,hex=False)
