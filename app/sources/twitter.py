import re 
from datetime import datetime, timezone
import httpx 
from app.sources.base import Media, MediaError 

STATUS_RE = re.compile(r"/status/(\d+)")
FAVICON = "https://x.com/favicon.ico"
TIMEOUT = 6.0
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:160.0) Gecko/20100101 Firefox/160.0"}

def _tweet_id(url: str) -> str:
    m = STATUS_RE.search(url)
    if not m: 
        raise MediaError(f"X: no status id in {url!r}")
    return m.group(1)

def _iso_date(ts: int | float | None) -> str | None:
    if not ts:
        return None
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")

def _author_label(name: str, handle: str) -> str:
    if name and handle: 
        return f"{name} (@{handle})"
    return f"@{handle}" if handle else name

def _append_quote(text: str, handle: str | None, qtext: str | None) -> str: 
    if not qtext: 
        return text
    prefix = f"@{handle}: " if handle else ""
    return f"{text}\n\n> {prefix}{qtext}".strip()

def _from_fx(t: dict) -> Media:
    author = t.get("author") or {}
    handle = author.get("screen_name") or ""
    label = _author_label(author.get("name") or "", handle)
    quote = t.get("quote") or {}
    desc = _append_quote(t.get("text") or "", (quote.get("author") or {}).get("screen_name"), quote.get("text"))
    media = t.get("media") or quote.get("media") or {}
    videos = media.get("videos") or []
    photos = media.get("photos") or []
    mosaic = media.get("mosaic") or {}
    mtype, murl, thumb, w, h = "link", None, None, None, None
    if videos and videos[0].get("url"):
        v = videos[0]
        mtype, murl, thumb = "video", v["url"], v.get("thumbnail_url")
        w, h = v.get("width"), v.get("height")
    elif photos:
        mtype = "photo"
        fmts = mosaic.get("formats") or {}
        mosaic_url = mosaic.get("url") or fmts.get("jpeg") or fmts.get("webp")
        if mosaic_url:
            murl, w, h = mosaic_url, mosaic.get("width"), mosaic.get("height")
        elif photos[0].get("url"):
            p = photos[0]
            murl, w, h = p["url"], p.get("width"), p.get("height")
    return Media(
        media_url=murl,
        type=mtype,
        title=label,
        description=desc or None,
        thumbnail_url=thumb,
        author_name=label or None,
        author_url=author.get("url") or (f"https://x.com/{handle}" if handle else None),
        site_name="X",
        favicon=FAVICON,
        published_at=_iso_date(t.get("created_timestamp")),
        width=w,
        height=h,
        view_count=t.get("views"),
        like_count=t.get("likes"),
        comment_count=t.get("replies"),
        repost_count=t.get("retweets"),
    )

def _from_vx(d: dict) -> Media: 
    handle = d.get("user_screen_name") or ""
    label = _author_label(d.get("user_name") or "", handle)
    qrt = d.get("qrt") or {}
    desc = _append_quote(d.get("text") or "", qrt.get("user_screen_name"), qrt.get("text"))
    items = d.get("media_extended") or qrt.get("media_extended") or []
    vids = [m for m in items if m.get("type") in ("video", "gif") and m.get("url")]
    imgs = [m for m in items if m.get("type") == "image" and m.get("url")]
    mtype, murl, thumb, w, h = "link", None, None, None, None
    if vids:
        v = vids[0]
        size = v.get("size") or {}
        mtype, murl, thumb = "video", v["url"], v.get("thumbnail_url")
        w, h = size.get("width"), size.get("height")
    elif d.get("combinedMediaUrl"):
        mtype, murl = "photo", d["combinedMediaUrl"]
    elif imgs:
        p = imgs[0]
        size = p.get("size") or {}
        mtype, murl = "photo", p["url"]
        w, h = size.get("width"), size.get("height")
    return Media(
        media_url=murl,
        type=mtype,
        title=label,
        description=desc or None,
        thumbnail_url=thumb,
        author_name=label or None,
        author_url=f"https://x.com/{handle}" if handle else None,
        site_name="X",
        favicon=FAVICON,
        published_at=_iso_date(d.get("date_epoch")),
        width=w,
        height=h,
        like_count=d.get("likes"),
        comment_count=d.get("replies"),
        repost_count=d.get("retweets"),
    )

async def resolve(url: str) -> Media: 
    """
        Resolves a X/Twitter post (incl. media)
    """
    tid = _tweet_id(url)
    async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True, headers=HEADERS) as c:
        for origin, parser in (
            ("https://api.fxtwitter.com", lambda d: _from_fx(d["tweet"])),
            ("https://api.vxtwitter.com", _from_vx),
        ):
            try: 
                r = await c.get(f"{origin}/i/status/{tid}")
                r.raise_for_status()
                return parser(r.json())
            except Exception:
                pass
    raise MediaError(f"X: failed to resolve {tid}")