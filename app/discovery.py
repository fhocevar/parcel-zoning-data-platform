import httpx
def discover_hays_parcel_services():
    queries=['Hays County parcels type:"Feature Service"','"Hays County" parcels type:"Feature Service"','"Hays CAD" parcels type:"Feature Service"']; out=[]; seen=set()
    with httpx.Client(timeout=30,follow_redirects=True) as c:
      for q in queries:
       r=c.get('https://www.arcgis.com/sharing/rest/search',params={'f':'json','q':q,'num':50}); r.raise_for_status()
       for i in r.json().get('results',[]):
        if i.get('type')!='Feature Service' or i.get('id') in seen: continue
        seen.add(i.get('id')); out.append({k:i.get(k) for k in ('title','owner','id','url','modified')})
    return out
