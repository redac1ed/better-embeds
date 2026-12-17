import asyncio
import re
from urllib.parse import urlparse
import yt_dlp
from app.sources.base import Media, MediaError, from_fixer, build_media, metadata

ORIGINS = ("https://instafix.zzinstagram.com", "https://uuinstagram.com")
PATH_RE = re.compile(r"/(p|reel|reels|tv)/([A-Za-z0-9_-]+)")
HANDLE_RE = re.compile(r"- ([\w.]+) on [A-Z][a-z]+ \d")
FORMAT = "best[vcodec!=none][acodec!=none]/best"
FAVICON = "https://www.instagram.com/favicon.ico"

def _path(url: str) -> str:
    m = PATH_RE.search(urlparse(url).path)
    if not m:
        raise MediaError(f"IG: no shortcode in {url!r}")
    kind = "reel" if m.group(1).startswith("reel") else m.group(1)
    return f"/{kind}/{m.group(2)}/"

def _info(url: str) -> dict:
    try:
        with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "format": FORMAT}) as y:
            info = y.extract_info(url, download=False)
    except Exception:
        return {}
    if not info:
        return {}
    if info.get("_type") == "playlist":
        info = next((e for e in info.get("entries") or [] if e and e.get("url")), {})
    return info

async def _fixer(path: str) -> dict | None:
    try:
        return await from_fixer([(origin + path, origin) for origin in ORIGINS])
    except MediaError:
        return None

def _from_meta(meta: dict) -> dict:
    images = meta.get("images") or []
    if not images:
        raise MediaError("IG: no media from yt-dlp, fixers or metadata")
    return {"media_url": images[0], "type": "photo", "title_hint": "", "description_hint": None, "width": None, "height": None}

def _video(i: dict) -> Media:
    handle = i.get("channel") or ""
    up = i.get("upload_date")
    dims = max(((f["width"], f["height"]) for f in i.get("formats") or [] if f.get("width") and f.get("height")), default=(None, None))
    return Media(
        media_url=i["url"],
        type="video",
        title=f"@{handle}" if handle else "",
        description=i.get("description"),
        thumbnail_url=i.get("thumbnail"),
        author_name=f"@{handle}" if handle else None,
        author_url=f"https://www.instagram.com/{handle}/" if handle else None,
        site_name="Instagram",
        favicon=FAVICON,
        published_at=f"{up[:4]}-{up[4:6]}-{up[6:]}" if up and len(up) == 8 else None,
        width=dims[0],
        height=dims[1],
        view_count=i.get("view_count"),
        like_count=i.get("like_count"),
        comment_count=i.get("comment_count")
    )

async def resolve(url: str) -> Media:
    """
        Resolves an IG post/reel 
    """
    path = _path(url)
    fixer_task = asyncio.create_task(_fixer(path))
    i = await asyncio.to_thread(_info, "https://www.instagram.com" + path)
    if i.get("url"):
        fixer_task.cancel()
        return _video(i)
    meta = await metadata(url)
    fixer = await fixer_task or _from_meta(meta)
    m = HANDLE_RE.search(meta.get("description") or "")
    handle = fixer["title_hint"].lstrip("@").strip() or (m.group(1) if m else "")
    fixer["title_hint"] = f"@{handle}" if handle else ""
    author_url = f"https://www.instagram.com/{handle}/" if handle else None
    return await build_media(url, fixer, "Instagram", author_url, FAVICON, meta)