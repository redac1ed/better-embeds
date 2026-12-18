from urllib.parse import urlencode
from fastapi import APIRouter, Request, Query
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from app.models import Embed
from app.providers import find_provider
from app.urls import normalize_url, domain_of
from app import sources, oembed
import logging

log = logging.getLogger(__name__)
templates = Jinja2Templates(directory="app/templates")
router = APIRouter()
SUPPORTED = {
    "youtube": r"(?:youtu\.be/|youtube\.com/(?:watch\?\S*v=|shorts/|embed/|live/))[A-Za-z0-9_-]{11}",
    "tiktok": r"(?:vm|vt)\.tiktok\.com/[\w.-]+|tiktok\.com/(?:t/[\w.-]+|@[\w.-]+/(?:video|photo)/\d+)",
    "instagram": r"instagram\.com/(?:p|reel|reels|tv)/[\w-]+",
    "twitter": r"(?:twitter|x)\.com/(?:[\w.]+|i/web)/status/\d+",
    "reddit": r"reddit\.com/(?:(?:r|u|user)/[\w-]+/)?comments/\w+|redd\.it/\w+",
}

def _humanize(n: int) -> str:
    for unit, step in (("B", 1_000_000_000), ("M", 1_000_000), ("K", 1_000)):
        if n >= step:
            return f"{n / step:.1f}".rstrip("0").rstrip(".") + unit
    return str(n)

def _stats_line(e: Embed) -> str:
    parts = []
    if e.view_count:
        parts.append(f"\N{EYES} {_humanize(e.view_count)}")
    if e.like_count:
        parts.append(f"\N{HEAVY BLACK HEART} {_humanize(e.like_count)}")
    if e.comment_count:
        parts.append(f"\N{SPEECH BALLOON} {_humanize(e.comment_count)}")
    if e.repost_count:
        parts.append(f"\N{CLOCKWISE RIGHTWARDS AND LEFTWARDS OPEN CIRCLE ARROWS} {_humanize(e.repost_count)}")
    return "  ".join(parts)

def _oembed_url(base_url: str, e: Embed) -> str:
    provider = " \N{BULLET} ".join(p for p in (e.site_name or e.provider, e.author_name) if p)
    author = "  \N{BULLET}  ".join(p for p in (_stats_line(e), (e.published_at or "")[:10]) if p)
    query = urlencode({"provider": provider, "provider_url": e.author_url or e.url, "author": author, "author_url": e.url})
    return base_url.rstrip("/") + "/oembed.json?" + query

def _http_url(u: str | None) -> str | None:
    return u if u and u.startswith(("https://", "http://")) else None

async def build_embed(clean: str, base_url: str | None = None) -> Embed:
    """
        Resolves a URL to an Embed card
    """
    provider = find_provider(clean)
    if provider and provider.name in sources.SOURCES: 
        try: 
            m = await sources.resolve(provider.name, clean)
            media_url = m.media_url
            if base_url and media_url and media_url.startswith("/"):
                media_url = base_url.strip("/") + media_url
            elif media_url and not media_url.startswith(("https://", "http://", "/")):
                media_url = None
            return Embed(
                url=clean, 
                provider=provider.name, 
                site_name=m.site_name or provider.name,
                type=m.type, source="media",
                title=m.title or None,
                thumbnail_url=_http_url(m.thumbnail_url),
                media_url=media_url,
                description=m.description,
                author_name=m.author_name,
                author_url=_http_url(m.author_url),
                favicon=_http_url(m.favicon),
                published_at=m.published_at,
                width=m.width,
                height=m.height,
                aspect_ratio=round(m.width / m.height, 4) if m.width and m.height else None,
                view_count=m.view_count,
                like_count=m.like_count,
                comment_count=m.comment_count,
                repost_count=m.repost_count
            )
        except Exception as e:
            log.warning("source %s failed for %s: %s", provider.name, clean, e)
    if provider: 
        try: 
            e = await oembed.resolve(clean, provider)
            e.author_url = _http_url(e.author_url)
            e.thumbnail_url = _http_url(e.thumbnail_url)
            return e
        except Exception as e:
            log.warning("oembed %s failed for %s: %s", provider.name, clean, e  )
    domain = domain_of(clean)
    return Embed(
        url=clean, 
        provider=domain, 
        site_name=domain,
        type="link",
        source="fallback"
    )

def _target(path: str, request: Request) -> str:
    raw = path
    if not raw:
        return ""
    for scheme in ("https", "http"):
        if raw.startswith(f"{scheme}:/") and not raw.startswith(f"{scheme}://"):
            raw = f"{scheme}://" + raw[len(f"{scheme}:/"):]
            break
    qs = request.url.query
    if qs: 
        raw = f"{raw}?{qs}"
    return raw

@router.api_route("/favicon.ico", methods=["GET", "HEAD"])
async def favicon():
    return FileResponse("app/static/favicon.svg", media_type="image/svg+xml")

@router.get("/oembed.json")
async def oembed_json(provider: str = "", provider_url: str = "", author: str = "", author_url: str = ""): 
    return {"version": "1.0", "type": "link", "provider_name": provider, "provider_url": provider_url, "author_name": author, "author_url": author_url}

@router.api_route("/{path:path}", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def embed_page(path: str, request: Request, url: str | None = Query(None)): 
    raw = url if not path else _target(path, request)
    if not raw:
        return templates.TemplateResponse(request, "home.html", {"base": str(request.base_url).rstrip("/"), "patterns": list(SUPPORTED.values())})
    ctx = {"embed": None, "error": None, "page_url": str(request.url), "stats_line": "", "og_description": None, "oembed_url": None}
    try:
        clean = normalize_url(raw)
    except ValueError as e:
        ctx["error"] = str(e)
        return templates.TemplateResponse(request, "embed.html", ctx, status_code=400)
    embed = await build_embed(clean, str(request.base_url))
    if embed.source == "fallback":
        ctx["error"] = "Oops! Either that link isn't supported, or it's missing the required ID."
        return templates.TemplateResponse(request, "embed.html", ctx, status_code=422)
    ctx["embed"] = embed
    ctx["stats_line"] = _stats_line(embed)
    ctx["og_description"] = embed.description
    ctx["oembed_url"] = _oembed_url(str(request.base_url), embed)
    return templates.TemplateResponse(request, "embed.html", ctx)