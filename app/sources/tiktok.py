from urllib.parse import urlparse, urlunparse
from app.sources.base import Media, from_fixer, build_media

async def resolve(url: str) -> Media:
    """
        Resolves a TikTok video through `tnktok.com`
    """
    p = urlparse(url)
    fixer_url = urlunparse(p._replace(scheme="https", netloc="tnktok.com", query="", fragment=""))
    fixer = await from_fixer([(fixer_url, "https://tnktok.com")])
    handle = next((seg for seg in p.path.split("/") if seg.startswith("@")), "")
    author_url = f"https://www.tiktok.com/{handle}" if handle else None
    return await build_media(url, fixer, "TikTok", author_url, "https://www.tiktok.com/favicon.ico")