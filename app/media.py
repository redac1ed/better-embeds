import time 
import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse
import httpx
import asyncio



PRIMARY_API = "https://cnv.cx"
PRIMARY_ORIGIN = "https://iframe.y2meta-uk.com"
BACKUP_API = "https://api.e-code.pl"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:160.0) Gecko/20100101 Firefox/160.0",
    "Accept": "*/*",
    "Origin": "https://e-code.pl",
    "Referer": "https://e-code.pl/",
}
PRIMARY_HEADERS = {
    "User-Agent": HEADERS["User-Agent"],
    "Accept": "*/*",
    "Origin": PRIMARY_ORIGIN,
    "Referer": PRIMARY_ORIGIN + "/",
}
TIMEOUT = 10.0
POLL_INTERVAL = 1.0 
POLL_MAX = 30
DONE = 3
SESSION_TTL = 300.0
_session: tuple[float, str] | None = None

class MediaError(Exception): 
    """
        Raised when direct media URL does not respond
    """

@dataclass
class Media:
    media_url: str
    title: str = ""
    thumbnail_url: str | None = None

def youtube_id(url: str) -> str: 
    """
        Get the 11-char id out of YT URLS and its variants
    """
    p = urlparse(url)
    host = p.hostname or ""
    if host.endswith("youtu.be"):
        vid = p.path.lstrip("/").split("/")[0]
    elif "/shorts/" in p.path or "/embed/" in p.path:
        vid = p.path.split("/")[2]
    else: 
        vid = parse_qs(p.query).get("v", [""])[0]
    if len(vid) != 11:
        raise MediaError(f"no YT id in {url!r}")
    return vid

def _ms() -> int:
    return int(time.time() * 1000)

def _clean_title(filename: str) -> str:
    """
        Strip the quality tags from the video names
    """
    name = re.sub(r"\.[a-z0-9]{2,4}$", "", filename, flags=re.I)
    name = re.sub(r"\s*\(\d+p,[^)]*\)\s*$", "", name)
    return name.strip()

async def _primary(vid: str, quality: str = "720") -> Media:
    """
        Primary method for YT video fetching
    """
    async with httpx.AsyncClient(headers=PRIMARY_HEADERS, timeout=TIMEOUT, follow_redirects=True) as client:
        r = await client.get(f"{PRIMARY_API}/v2/sanity/key", params={"id": vid})
        key = r.json().get("key")
        if not key: 
            raise MediaError("YT: no key")

        r = await client.post(
            f"{PRIMARY_API}/v2/converter",
            headers={"key": key, "Content-Type": "application/x-www-form-urlencoded"},
            data={
                "link": f"https://youtu.be/{vid}",
                "format": "mp4",
                "audioBitrate": "128",
                "videoQuality": quality,
                "vCodec": "h264",
            },
        )
        data = r.json()
        if data.get("status") != "tunnel" or not data.get("url"):
            raise MediaError(f"convert error: {data!r}")

        return Media(media_url=data["url"], title=_clean_title(data.get("filename", "")))

async def _convert_endpoint(client: httpx.AsyncClient, *, force: bool = False) -> str:
    global _session
    now = time.time()
    if not force and _session and _session[0] > now:
        return _session[1]

    r = await client.get(f"{BACKUP_API}/api/v1/auth")
    key = r.json().get("key")
    if not key: 
        raise MediaError("YT: auth returned no key")

    r = await client.get(
        f"{BACKUP_API}/api/v1/init",
        headers={"Authorization": f"Bearer {key}"}
    )
    convert_url = r.json().get("convertURL")
    if not convert_url: 
        raise MediaError("YT: init returned no convertURL")

    _session = (now + SESSION_TTL, convert_url)
    return convert_url

async def _ecode(vid: str, fmt: str = "mp4") -> Media: 
    """
        For YT, fetch the direct MP4 URL (if possible) for video id 
        TBD
    """
    global _session

    async with httpx.AsyncClient(headers=HEADERS, timeout=TIMEOUT, follow_redirects=True) as client:
        data: dict = {}
        for attempt in range(2):
            convert_url = await _convert_endpoint(client, force=attempt > 0)
            inner = f"{convert_url}&v={vid}&f={fmt}&_={_ms()}"
            r = await client.get(f"{BACKUP_API}/fetch", params={"url": inner})
            data = r.json()
            if str(data.get("error", "1")) == "0" and data.get("downloadURL"):
                break
            _session = None   
        else:
            raise MediaError(f"convert error: {data!r}")

        progress_url = data.get("progressURL")
        download_url = data["downloadURL"]
        title = data.get("title", "") or ""

        if progress_url:
            for _ in range(POLL_MAX):
                r = await client.get(
                    f"{BACKUP_API}/fetch",
                    params={"url": f"{progress_url}&_={_ms()}"},
                )
                p = r.json()
                title = p.get("title", "") or title
                if int(p.get("progress", 0)) >= DONE:
                    break
                await asyncio.sleep(POLL_INTERVAL)
            else:
                raise MediaError("YT: convert timed out")

        return Media(media_url=download_url, title=title)

async def resolve(video_url: str, fmt: str = "mp4") -> Media:
    """
        Resolve a direct media URL
    """
    vid = youtube_id(video_url)
    try:
        media = await _primary(vid)
    except Exception:
        media = await _ecode(vid, fmt)
    if not media.thumbnail_url:
        media.thumbnail_url = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
    return media