import httpx
from app.config import get_settings
def layer_metadata(url):
    s=get_settings()
    with httpx.Client(timeout=s.request_timeout_seconds,follow_redirects=True) as c:
        r=c.get(url,params={"f":"json"}); r.raise_for_status(); d=r.json()
        if "error" in d: raise RuntimeError(d["error"])
        return d
def iter_geojson_features(url):
    s=get_settings(); offset=0
    with httpx.Client(timeout=s.request_timeout_seconds,follow_redirects=True) as c:
        while True:
            p={"f":"geojson","where":"1=1","outFields":"*","returnGeometry":"true","outSR":"4326","resultOffset":offset,"resultRecordCount":s.arcgis_page_size}
            r=c.get(url.rstrip("/")+"/query",params=p); r.raise_for_status(); d=r.json()
            if "error" in d: raise RuntimeError(d["error"])
            fs=d.get("features",[])
            if not fs: break
            yield from fs; offset += len(fs)
            if len(fs)<s.arcgis_page_size: break
