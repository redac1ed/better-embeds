from fastapi import FastAPI, HTTPException, Query
from app.models import Embed
from app.urls import domain_of, normalize_url
from typing import Annotated
from app import media, oembed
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

    if provider and provider.name == "youtube":
        try:
            m = await media.resolve(clean)
            return Embed(
                url=clean, provider="youtube", site_name="YouTube",
                type="video", source="media",
                title=m.title or None,
                thumbnail_url=m.thumbnail_url,
                media_url=m.media_url,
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