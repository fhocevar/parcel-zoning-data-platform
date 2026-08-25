import re
def normalize_text(v):
    if v is None: return None
    x=re.sub(r"\s+"," ",str(v)).strip()
    return x or None
def is_residential(code,name):
    c=(normalize_text(code) or "").upper(); n=(normalize_text(name) or "").upper()
    return c.startswith("R") or n.startswith("RESIDENTIAL")
