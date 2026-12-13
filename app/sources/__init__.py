from fastapi.responses import StreamingResponse
from app.sources.base import Media, MediaError
from app.sources import youtube

SOURCES = {
    "youtube": youtube
}

async def resolve(provider: str, url: str) -> Media: 
    source = SOURCES.get(provider)
    if source is None: 
        raise MediaError(f"no source for {provider!r}")
    return await source.resolve(url)

async def stream(provider: str, media_id: str, range_header: str | None):
    source = SOURCES.get(provider)
    if source is None or not hasattr(source, "stream"): 
        raise MediaError(f"no stream for {provider!r}")
    return await source.stream(media_id, range_header
                               )