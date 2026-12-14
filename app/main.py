from fastapi import FastAPI, HTTPException, Query, Request
from app.models import Embed
from app.urls import domain_of, normalize_url
from typing import Annotated
from app import oembed, sources
from app.providers import find_provider

app = FastAPI(
    title="better-embeds",
    description="An embed site for images, videos and more, supporting major platforms like YT, IG, TikTok etc.",
    version="0.0.67"
)

@app.get("/api/health")
async def health():
    return {"status": "ok"}

@app.get("/api/embed", response_model=Embed)
async def get_embed(url: Annotated[str, Query(description="The link to embed", min_length=1)]):
    try: 
        clean = normalize_url(url)
    except ValueError as e: 
        raise HTTPException(status_code=400, detail=str(e))

    provider = find_provider(clean)

    if provider and provider.name in sources.SOURCES:
        try:
            m = await sources.resolve(provider.name, clean)
            return Embed(
                url=clean, provider=provider.name, site_name=m.site_name or provider.name,
                type=m.type, source="media",
                title=m.title or None,
                thumbnail_url=m.thumbnail_url,
                media_url=m.media_url,
                description=m.description,
                author_name=m.author_name,
                author_url=m.author_url,
                favicon=m.favicon,
                published_at=m.published_at,
                width=m.width,
                height=m.height,
                aspect_ratio=round(m.width / m.height, 4) if m.width and m.height else None,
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
        source="fallback",
    )

@app.get("/api/stream/{provider}/{media_id}")
async def get_stream(provider: str, media_id: str, request: Request):
    try:
        return await sources.stream(provider, media_id, request.headers.get("range"))
    except sources.MediaError as e:
        raise HTTPException(status_code=502, detail=str(e))