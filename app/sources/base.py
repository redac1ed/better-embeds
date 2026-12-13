from dataclasses import dataclass

class MediaError(Exception):
    pass

@dataclass
class Media:
    media_url: str 
    title: str = ""
    thumbnail_url: str | None = None
    site_name: str | None = None 