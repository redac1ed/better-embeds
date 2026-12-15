from urllib.parse import urlparse, urlunparse
from app.sources.base import Media, from_fixer
import yt_dlp
import asyncio

def _info(url: str) -> dict:
    try: 
        with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "skip_download": True}) as y:
            return y.extract_info(url, download=False)
    except Exception:
        return {}

async def resolve(url: str) -> Media:
    """
        Resolves a TikTok video through `tnktok.com`
    """
    p = urlparse(url)
    fixer_url = urlunparse(p._replace(scheme="https", netloc="tnktok.com", query="", fragment=""))
    info_task = asyncio.create_task(asyncio.to_thread(_info, url))
    fixer = await from_fixer([(fixer_url, "https://tnktok.com")])
    i = await info_task
    up = i.get("upload_date")
    handle = i.get("uploader") or next((s[1:] for s in p.path.split("/") if s.startswith("@")), "")
    return Media(
        media_url=fixer["media_url"],
        type=fixer["type"],
        title=fixer["title_hint"] or i.get("title") or "",
        description=i.get("description") or fixer["description_hint"],
        thumbnail_url=i.get("thumbnail"),
        author_name=i.get("channel") or i.get("uploader"),
        author_url=i.get("uploader_url") or (f"https://www.tiktok.com/@{handle}" if handle else None),
        site_name="TikTok",
        favicon="https://www.tiktok.com/favicon.ico",
        published_at=f"{up[:4]}-{up[4:6]}-{up[6:]}" if up and len(up) == 8 else None,
        width=fixer["width"],
        height=fixer["height"],
        view_count=i.get("view_count"),
        like_count=i.get("like_count"),
        comment_count=i.get("comment_count"),
        repost_count=i.get("repost_count"),
    )