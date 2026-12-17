from urllib.parse import urlparse, urlunparse

MAX_URL_LENGTH = 2048

def normalize_url(raw: str) -> str: 
    """
        Cleans up a link, else returns a `ValueError`
    """
    url = raw.strip()
    if not url: 
        raise ValueError("URL is empty")
    if len(url) > MAX_URL_LENGTH:
        raise ValueError("URL too long")
    if any(ord(c) < 32 for c in url):
        raise ValueError("Invalid characters in URL")
    if "://" not in url: 
        url = "https://" + url

    parts = urlparse(url)
    if parts.scheme not in ("http", "https"):
        raise ValueError("Only HTTP/HTTPS links supported")
    if parts.username or parts.password:
        raise ValueError("Credentials in URL not allowed")
    if not parts.hostname or "." not in parts.hostname:
        raise ValueError("No valid domain in URL")

    return urlunparse(
        parts._replace(
            scheme=parts.scheme.lower(),
            netloc=parts.netloc.lower(),
            fragment="",
        )
    )

def domain_of(url: str) -> str: 
    """
        Parses `[www/m].youtube.com` to `youtube.com` (as an example, can be used for other providers as well)
    """
    host = urlparse(url).hostname or ""
    return host.removeprefix("www.").removeprefix("m.")