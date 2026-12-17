import re
import time
import httpx
from dataclasses import dataclass
from selectolax.lexbor import LexborHTMLParser
from datetime import datetime


BOT_UA = "TelegramBot (like TwitterBot)"
TIMEOUT = 6.0
METADATA_API = "https://api.metadata.party/extract"
METADATA_TTL = 3600.0
_meta_cache: dict[str, tuple[float, dict]] = {}
_LIKES = re.compile(r"(\d[\d.,]*[KMB]?)\s+likes?", re.I)
_COMMENTS = re.compile(r"(\d[\d.,]*[KMB]?)\s+comments?", re.I)
_DATE = re.compile(r"on ([A-Z][a-z]+ \d{1,2}, \d{4})")
_SCALE = {"K": 1_000, "M": 1_000_000, "B": 1_000_000_000}

class MediaError(Exception):
    pass

@dataclass
class Media:
    media_url: str | None = None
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
    view_count: int | None = None
    like_count: int | None = None
    comment_count: int | None = None 
    repost_count: int | None = None 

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
            r = await c.post(METADATA_API, json={"url": url})
            data = r.json() if r.status_code == 200 else {}
    except Exception:
        data = {}
    if len(_meta_cache) >= 500:
        _meta_cache.pop(next(iter(_meta_cache)))
    _meta_cache[url] = (time.time(), data)
    return data

def _count(pattern: re.Pattern, text: str) -> int | None:
    m = pattern.search(text)
    if not m: 
        return None 
    raw = m.group(1).replace(",", "").upper()
    try: 
        return int(float(raw.rstrip("KMB")) * _SCALE.get(raw[-1], 1))
    except ValueError:
        return None

def _iso_date(text: str) -> str | None:
    m = _DATE.search(text)
    if not m: 
        return None
    try: 
        return datetime.strptime(m.group(1), "%B %d, %Y").strftime("%Y-%m-%d")
    except ValueError:
        return None

async def build_media(url: str, fixer: dict, site_name: str, author_url: str | None, favicon: str | None, meta: dict | None = None) -> Media:
    """
        Returns the media URL with other metadata
    """
    if meta is None:
        meta = await metadata(url)
    desc = meta.get("description") or ""
    images = meta.get("images") or []
    return Media(
        media_url=fixer["media_url"],
        type=fixer["type"],
        title=fixer["title_hint"] or meta.get("title") or "",
        description=fixer["description_hint"] or meta.get("description"),
        thumbnail_url=images[0] if images else None,
        author_name=fixer["title_hint"] or None,
        author_url=author_url,
        site_name=site_name,
        favicon=favicon,
        published_at=_iso_date(desc),
        width=fixer["width"],
        height=fixer["height"],
        like_count=_count(_LIKES, desc),
        comment_count=_count(_COMMENTS, desc)
    )