import os
import time
import httpx
from dataclasses import dataclass
from selectolax.lexbor import LexborHTMLParser
from dotenv import load_dotenv

load_dotenv()

BOT_UA = "TelegramBot (like TwitterBot)"
TIMEOUT = 15.0
LINKPREVIEW_KEY = os.environ.get("LINKPREVIEW_KEY", "")
METADATA_API = "https://api.linkpreview.net/"
METADATA_TTL = 3600.0
_meta_cache: dict[str, tuple[float, dict]] = {}

class MediaError(Exception):
    pass

@dataclass
class Media:
    media_url: str
    type: str = "video"
    title: str = ""
    description: str | None = None
    thumbnail_url: str | None = None
    author_name: str | None = None
    author_url: str | None = None
    site_name: str | None = None
    favicon: str | None = None
    published_at: str | None = None
    width: int | None = None
    height: int | None = None

async def fetch_meta(url: str) -> dict[str, str]:
    """
        Fetch a page as a bot and collect its `og:/twitter:` meta tags
    """
    async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True, headers={"User-Agent": BOT_UA}) as c:
        r = await c.get(url)
        r.raise_for_status()
    meta: dict[str, str] = {}
    for node in LexborHTMLParser(r.text).css("meta"):
        key = node.attributes.get("property") or node.attributes.get("name")
        val = node.attributes.get("content")
        if key and val:
            meta.setdefault(key, val)
    return meta

async def from_fixer(candidates: list[tuple[str, str]]) -> dict:
    """
        Tries to fetch the media url from defined sources
    """
    error = None
    for fixer_url, origin in candidates:
        try:
            meta = await fetch_meta(fixer_url)
        except Exception as e:
            error = e
            continue
        video = meta.get("og:video:secure_url") or meta.get("og:video") or meta.get("twitter:player:stream")
        image = meta.get("og:image") or meta.get("twitter:image")
        target = video or image
        if not target:
            continue
        def dim(key: str) -> int | None:
            v = meta.get(key)
            return int(v) if v and v.isdigit() and v != "0" else None
        return {
            "media_url": target if target.startswith("http") else origin + target,
            "type": "video" if video else "photo",
            "title_hint": meta.get("og:title", ""),
            "description_hint": meta.get("og:description"),
            "width": dim("og:video:width"),
            "height": dim("og:video:height"),
        }
    raise MediaError(f"no media from fixer ({error})")

async def metadata(url: str) -> dict:
    """
        Fetches the metadata of any media from `linkpreview.net`
    """
    hit = _meta_cache.get(url)
    if hit and time.time() - hit[0] < METADATA_TTL:
        return hit[1]
    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as c:
            r = await c.get(METADATA_API, params={"q": url}, headers={"X-Linkpreview-Api-Key": LINKPREVIEW_KEY})
            data = r.json() if r.status_code == 200 else {}
    except Exception:
        data = {}
    _meta_cache[url] = (time.time(), data)
    return data

async def build_media(url: str, fixer: dict, site_name: str, author_url: str | None, favicon: str | None) -> Media:
    """
        Returns the media URL with other metadata
    """
    meta = await metadata(url)
    return Media(
        media_url=fixer["media_url"],
        type=fixer["type"],
        title=fixer["title_hint"] or meta.get("title") or "",
        description=fixer["description_hint"] or meta.get("description"),
        thumbnail_url=meta.get("image"),
        author_name=fixer["title_hint"] or None,
        author_url=author_url,
        site_name=site_name,
        favicon=favicon,
        width=fixer["width"],
        height=fixer["height"],
    )