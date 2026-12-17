import re 
from urllib.parse import urlparse
import httpx
from app.sources.base import Media, MediaError, fetch_meta

SITE_RE = re.compile(r"^u/([\w-]+)\s+on\s+([ru]/[\w-]+)(?:\s+-\s+\S+\s+([\d,]+)\s*\|\s*\S+\s+([\d,]+))?")
FAVICON = "https://www.reddit.com/favicon.ico"

def _dim(meta: dict[str, str], *keys: str) -> int | None:
    for k in keys: 
        v = meta.get(k)
        if v and v.isdigit() and v != "0":
            return int(v)
    return None

def _int(raw: str | None) -> int | None:
    return int(raw.replace(",", "")) if raw else None

async def _oembed_title(url: str) -> str:
    try: 
        async with httpx.AsyncClient(timeout=5.0, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"}) as c: 
            r = await c.get("https://www.reddit.com/oembed", params={"url": url, "format": "json"})
            if r.status_code == 200:
                return r.json().get("title") or ""
    except Exception: 
        pass 
    return ""

async def resolve(url: str) -> Media: 
    """
        Resolves a Reddit post (incl. images/videos)
    """
    path = urlparse(url).path
    if not path or path == "/":
        raise MediaError(f"Reddit: no post path in {url!r}")
    meta = await fetch_meta(f"https://vxreddit.com{path}")
    site_raw = meta.get("og:site_name", "")
    video = meta.get("og:video:secure_url") or meta.get("og:video") or meta.get("twitter:player:stream")
    image = meta.get("og:image") or meta.get("twitter:image")
    if meta.get("og:description") == "Failed to get data from Reddit" or (not site_raw and not video and not image):
        raise MediaError(f"Reddit: post not found for {url!r}")

    m = SITE_RE.match(site_raw)
    author = m.group(1) if m else ""
    community = m.group(2) if m else ""
    likes = _int(m.group(3)) if m else None
    comments = _int(m.group(4)) if m else None

    title = meta.get("og:title") or ""
    desc = meta.get("og:description")
    if not title or title == "vxReddit":
        title = await _oembed_title(meta.get("og:url") or url) or title
        if title == "vxReddit":
            title = desc or community
    if desc == title: 
        desc = None

    if video: 
        mtype, murl, thumb = "video", video, image
        w = _dim(meta, "og:video:width", "twitter:player:width")
        h = _dim(meta, "og:video:height", "twitter:player:height")
    elif image:
        mtype, murl, thumb, w, h = "photo", image, None, None, None
    else:
        mtype, murl, thumb, w, h = "link", None, None, None, None

    return Media(
        media_url=murl,
        type=mtype,
        title=title,
        description=desc,
        thumbnail_url=thumb,
        author_name=f"u/{author}" if author else None,
        author_url=f"https://www.reddit.com/user/{author}/" if author else None,
        site_name=f"Reddit · {community}" if community else "Reddit",
        favicon=FAVICON,
        width=w,
        height=h,
        like_count=likes,
        comment_count=comments,
    )