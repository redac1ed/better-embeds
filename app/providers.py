from dataclasses import dataclass
from urllib.parse import urlparse

@dataclass(frozen=True)
class Provider: 
    name: str
    oembed: str
    domains: tuple[str, ...]

PROVIDERS: tuple[Provider, ...] = (
    Provider("youtube", "https://www.youtube.com/oembed", ("youtube.com", "youtu.be")),
    Provider("vimeo", "https://vimeo.com/api/oembed.json", ("vimeo.com",)),
    Provider("tiktok", "https://www.tiktok.com/oembed", ("tiktok.com",)),
    Provider("twitter", "https://publish.twitter.com/oembed", ("twitter.com", "x.com")),
    Provider("reddit", "https://www.reddit.com/oembed", ("reddit.com",)),
    Provider("spotify", "https://open.spotify.com/oembed", ("spotify.com",)),
    Provider("soundcloud", "https://soundcloud.com/oembed", ("soundcloud.com",)),
    Provider("bluesky", "https://embed.bsky.app/oembed", ("bsky.app",)),
    Provider("instagram", "https://api.instagram.com/oembed", ("instagram.com",)),
)

def find_provider(url: str) -> Provider | None: 
    """
        Return the oEmbed provider whose domain owns the URL
    """
    host = (urlparse(url).hostname or "").lower()
    for p in PROVIDERS: 
        if any(host == d or host.endswith("." + d) for d in p.domains):
            return p 
    return None