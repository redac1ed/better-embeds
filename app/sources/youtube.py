import asyncio
import re 
import time 
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse
import httpx
import yt_dlp
from fastapi.responses import StreamingResponse
from app.sources.base import Media, MediaError

CLIENTS = ("default", "tv_downgraded")
FORMAT = "best[ext=mp4][vcodec!=none][acodec!=none]/18"
TTL = 3 * 3600
CHUNK = 10 * 1024 * 1024
WARMUP = 20
TIMEOUT = 30.0
VID_RE = re.compile(r"[A-Za-z0-9_-]{11}")
RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)")

@dataclass
class Stream: 
    url: str
    headers: dict
    size: int
    mime: str
    title: str 
    at: float 

_http = httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True)
_cache: dict[str, Stream] = {}
_pending: dict[str, asyncio.Task] = {}

def youtube_id(url: str) -> str: 
    p = urlparse(url)
    host = p.hostname or ""
    if host.endswith("youtu.be"): 
        vid = p.path.lstrip("/").split("/")[0]
    elif "/shorts/" in p.path or "/embed/" in p.path: 
        vid = p.path.lstrip("/")[2]
    else:
        vid = parse_qs(p.query).get("v", [""])[0]
    if not VID_RE.fullmatch(vid):
        raise MediaError(f"no YT id in {url!r}")
    return vid

def _extract(vid: str, client: str) -> dict:
    opts = {"quiet": True, "no_warnings": True, "noplaylist": True, "format": FORMAT}
    if client != "default":
        opts["extractor_args"] = {"youtube": {"player_client": [client]}}
    with yt_dlp.YoutubeDL(opts) as ydl: 
        return ydl.extract_info(f"https://www.youtube.com/watch?v={vid}", download=False)

async def _probe_size(url: str, headers: dict) -> int | None:
    deadline = time.monotonic() + WARMUP
    while True: 
        r = await _http.get(url, headers={**headers, "Range": "bytes=0-0"})
        if r.status_code == 206:
            return int(r.headers["content-range"].rsplit("/", 1)[1])
        if r.status_code != 403 or time.monotonic() > deadline: 
            return None
        await asyncio.sleep(1)

async def _fetch(vid: str) -> Stream:
    errors = []
    for client in CLIENTS: 
        try: 
            info = await asyncio.to_thread(_extract, vid, client)
        except yt_dlp.utils.DownloadError as e:
            errors.append(f"{client}: {e}")
            continue
        headers = info.get("http_headers") or {}
        size = await _probe_size(info["url"], headers)
        if size is None:
            errors.append(f"{client}: googlevideo refused the URL")
            continue
        s = Stream(info["url"], headers, size, "video/" + info["ext"], info.get("title") or "", time.time())
        _cache[vid] = s 
        return s 
    raise MediaError("; ".join(errors))

async def _get(vid: str) -> Stream: 
    if not VID_RE.fullmatch(vid):
        raise MediaError(f"bad YT id {vid!r}")
    hit = _cache.get(vid)
    if hit and time.time() - hit.at < TTL: 
        return hit 
    task = _pending.get(vid)
    if task is None: 
        task = _pending[vid] = asyncio.create_task(_fetch(vid))
        task.add_done_callback(lambda _: _pending.pop(vid, None))
    return await task

async def _open(s:Stream, start: int, end: int) -> httpx.Response | None:
    req = _http.build_request("GET", s.url, headers={**s.headers, "Range": f"bytes={start}-{end}"})
    r = await _http.send(req, stream=True)
    if r.status_code in (200, 206): 
        return r 
    await r.aclose()
    return None

async def _relay(s: Stream, r: httpx.Response | None, start: int, end: int):
    pos = start
    try: 
        while r is not None: 
            async for chunk in r.aiter_bytes():
                yield chunk
            await r.aclose()
            pos = min(pos + CHUNK, end + 1)
            r = await _open(s, pos, min(pos + CHUNK - 1, end)) if pos <= end else None
    finally: 
        if r is not None:
            await r.aclose()

def _parse_range(header: str | None, size: int) -> tuple[int, int] | None: 
    m = RANGE_RE.fullmatch((header or "").strip())
    if not m or m.groups() == ("", ""):
        return None
    a, b = m.groups()
    if a: 
        start, end = int(a), min(int(b) if b else size - 1, size - 1)
    else: 
        start, end = max(0, size - int(b)), size - 1
    if start > end:
        return None
    return start, end 

async def resolve(url: str) -> Media:
    vid = youtube_id(url)
    s = await _get(vid) 
    return Media(
        media_url=f"/api/stream/youtube/{vid}",
        title=s.title,
        thumbnail_url=f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
        site_name="YouTube",
    )

async def stream(vid: str, range_header: str | None) -> StreamingResponse:
    s = await _get(vid)
    rng = _parse_range(range_header, s.size)
    start, end = rng or (0, s.size - 1)
    first = await _open(s, start, min(start + CHUNK - 1, end))
    if first is None:
        _cache.pop(vid, None)
        s = await _get(vid)
        first = await _open(s, start, min(start + CHUNK - 1, end))
        if first is None:
            raise MediaError("YT: googlevideo refused the stream")
    headers = {"Accept-Ranges": "bytes", "Content-Length": str(end - start + 1)}
    if rng:
        headers["Content-Range"] = f"bytes {start}-{end}/{s.size}"
    return StreamingResponse(
        _relay(s, first, start, end),
        status_code=206 if rng else 200,
        media_type=s.mime,
        headers=headers,
    )