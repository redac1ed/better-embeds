import httpx
from app.models import Embed
from app.providers import Provider

TIMEOUT = 8.0
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:160.0) Gecko/20100101 Firefox/160.0",
    "Accept": "application/json,*/*;q=0.8",
}
_TYPES = {"video", "photo", "rich", "link"}

async def resolve(url: str, provider: Provider) -> Embed: 
    """
        Call a known provider's oEmbed endpoint and map it to the Embed model
    """
    async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True, headers=HEADERS) as c: 
        r = await c.get(provider.oembed, params={"url": url, "format": "json"})
        r.raise_for_status()
        data = r.json()

    otype = data.get("type")
    if otype not in _TYPES: 
        otype = "rich" if data.get("html") else "link"

    w = data.get("width") if isinstance(data.get("width"), int) else None
    h = data.get("height") if isinstance(data.get("height"), int) else None
    ar = round(w / h, 4) if w and h else None

    return Embed(
        url=url,
        provider=provider.name,
        type=otype,
        source="oembed",
        title=data.get("title"),
        author_name=data.get("author_name"),
        author_url=data.get("author_url"),
        thumbnail_url=data.get("thumbnail_url"),
        site_name=data.get("provider_name") or provider.name,
        html=data.get("html"),
        width=w,
        height=h,
        aspect_ratio=ar,
    )