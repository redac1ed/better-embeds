import re
from urllib.parse import urlparse
from app.sources.base import Media, MediaError, from_fixer, build_media, metadata
import asyncio

ORIGINS = ("https://instafix.zzinstagram.com", "https://uuinstagram.com")
PATH_RE = re.compile(r"/(p|reel|reels|tv)/([A-Za-z0-9_-]+)")

def _path(url: str) -> str:
    m = PATH_RE.search(urlparse(url).path)
    if not m:
        raise MediaError(f"IG: no shortcode in {url!r}")
    kind = "reel" if m.group(1).startswith("reel") else m.group(1)
    return f"/{kind}/{m.group(2)}/"

async def resolve(url: str) -> Media:
    """
        Resolves an IG post/reel through the sources
    """
    path = _path(url)
    meta_task = asyncio.create_task(metadata(url))
    fixer = await from_fixer([(origin + path, origin) for origin in ORIGINS])
    handle = fixer["title_hint"].lstrip("@").strip()
    author_url = f"https://www.instagram.com/{handle}/" if handle else None
    return await build_media(url, fixer, "Instagram", author_url, "https://www.instagram.com/favicon.ico", await meta_task)