from app.sources.base import Media, MediaError
from app.sources import youtube, instagram, tiktok, twitter, reddit

SOURCES = {
    "youtube": youtube,
    "tiktok": tiktok,
    "instagram": instagram,
    "twitter": twitter,
    "reddit": reddit
}

async def resolve(provider: str, url: str) -> Media:
    source = SOURCES.get(provider)
    if source is None:
        raise MediaError(f"no source for {provider!r}")
    return await source.resolve(url)

async def stream(provider: str, media_id: str, range_header: str | None, head: bool = False):
    source = SOURCES.get(provider)
    if source is None or not hasattr(source, "stream"):
        raise MediaError(f"no stream for {provider!r}")
    return await source.stream(media_id, range_header, head=head)