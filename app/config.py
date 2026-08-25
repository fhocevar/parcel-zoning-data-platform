from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict
class Settings(BaseSettings):
    database_url:str="postgresql://postgres:postgres@localhost:5432/parcels"
    zoning_feature_url:str="https://services6.arcgis.com/vXZW4vAaPRr14z2s/ArcGIS/rest/services/Zoning/FeatureServer/0"
    parcels_hub_url:str="https://hays-county-haysgis.hub.arcgis.com/"
    parcels_feature_url:str=""
    arcgis_page_size:int=1000
    request_timeout_seconds:int=60
    model_config=SettingsConfigDict(env_file=".env",extra="ignore")
@lru_cache
def get_settings(): return Settings()
