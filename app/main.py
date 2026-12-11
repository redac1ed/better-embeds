from fastapi import FastAPI, HTTPException, Query
from app.models import Embed
from app.urls import domain_of, normalize_url
from typing import Annotated
from app import media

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

    domain = domain_of(clean)

    if domain in {"youtube.com", "youtu.be"}:
        try: 
            m = await media.resolve(clean)
            return Embed(
                url=clean,
                provider=domain,
                site_name=domain,
                type="video",
                source="media",
                title=m.title or None,
                media_url=m.media_url
            )
        except media.MediaError:
            pass

    return Embed(
        url=clean,
        provider=domain,
        site_name=domain,
        title="test"
    )