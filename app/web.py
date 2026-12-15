from fastapi import APIRouter, Request, Query
from fastapi.responses import HTMLResponse, Response
from fastapi.templating import Jinja2Templates
from app.models import Embed
from app.providers import find_provider
from app.urls import normalize_url, domain_of
from app import sources, oembed

templates = Jinja2Templates(directory="app/templates")
router = APIRouter()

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
            return Embed(
                url=clean, 
                provider=provider.name, 
                site_name=m.site_name or provider.name,
                type=m.type, source="media",
                title=m.title or None,
                thumbnail_url=m.thumbnail_url,
                media_url=media_url,
                description=m.description,
                author_name=m.author_name,
                author_url=m.author_url,
                favicon=m.favicon,
                published_at=m.published_at,
                width=m.width,
                height=m.height,
                aspect_ratio=round(m.width / m.height, 4) if m.width and m.height else None,
                view_count=m.view_count,
                like_count=m.like_count,
                comment_count=m.comment_count,
                repost_count=m.repost_count
            )
        except Exception:
            pass
    if provider: 
        try: 
            return await oembed.resolve(clean, provider)
        except Exception:
            pass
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
    if raw.startswith("https:/") and not raw.startswith("https://"): 
        raw = "https://" + raw[len("http://"):]
    qs = request.url.query
    if qs and "url=" not in qs:
        raw = f"{raw}?{qs}"
    return raw

@router.get("/favicon.ico")
async def favicon():
    return Response(status_code=204)

@router.get("/{path:path}", response_class=HTMLResponse)
async def embed_page(path: str, request: Request, url: str | None = Query(None)): 
    raw = url or _target(path, request)
    ctx = {"embed": None, "error": None, "page_url": str(request.url), "stats_line": "", "og_description": None}
    if not raw:
        return templates.TemplateResponse(request, "embed.html", ctx)
    try:
        clean = normalize_url(raw)
    except ValueError as e:
        ctx["error"] = str(e)
        return templates.TemplateResponse(request, "embed.html", ctx, status_code=400)
    embed = await build_embed(clean, str(request.base_url))
    ctx["embed"] = embed
    stats_line = _stats_line(embed)
    ctx["stats_line"] = stats_line
    og_desc = embed.description or ""
    if stats_line:
        og_desc = f"{stats_line}\n{og_desc}".strip()
    ctx["og_description"] = og_desc or None
    return templates.TemplateResponse(request, "embed.html", ctx)