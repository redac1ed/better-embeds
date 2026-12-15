from typing import Literal
from pydantic import BaseModel

EmbedType = Literal["video", "photo", "rich", "link"]
Source = Literal["oembed", "iframe", "discovery", "opengraph", "fallback", "media"]

class Embed(BaseModel):
    url: str 
    provider: str
    type: EmbedType = "link"
    source: Source = "fallback"
    title: str | None = None
    description: str | None = None
    author_name: str | None = None
    author_url: str | None = None
    thumbnail_url: str | None = None
    site_name: str | None = None 
    favicon: str | None = None
    published_at: str | None = None
    html: str | None = None
    width: int | None = None
    height: int | None = None
    aspect_ratio: float | None = None
    media_url: str | None = None
    view_count: int | None = None 
    like_count: int | None = None
    comment_count: int | None = None
    comment_count: int | None = None
    repost_count: int | None = None