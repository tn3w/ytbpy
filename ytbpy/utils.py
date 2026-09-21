import json
import re
from collections.abc import Iterator
from datetime import datetime
from urllib.error import URLError
from urllib.request import Request, urlopen

INNERTUBE_URL = "https://www.youtube.com/youtubei/v1"
INNERTUBE_CLIENT = {"clientName": "WEB", "clientVersion": "2.20250601.00.00", "hl": "en"}
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}
THUMBNAILS = {
    "default": ("default", 120, 90),
    "medium": ("mqdefault", 320, 180),
    "high": ("hqdefault", 480, 360),
    "standard": ("sddefault", 640, 480),
    "maxres": ("maxresdefault", 1280, 720),
}
VIDEO_RENDERERS = (
    "videoRenderer",
    "gridVideoRenderer",
    "compactVideoRenderer",
    "playlistVideoRenderer",
)


def fetch_url(url: str, timeout: float = 10, payload: dict | None = None) -> str | None:
    headers = dict(HEADERS)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"

    try:
        with urlopen(Request(url, data, headers), timeout=timeout) as response:
            return response.read().decode("utf-8", errors="ignore")
    except (URLError, TimeoutError):
        return None


def innertube(endpoint: str, timeout: float = 10, **fields) -> dict | None:
    payload = {"context": {"client": INNERTUBE_CLIENT}, **fields}
    response = fetch_url(f"{INNERTUBE_URL}/{endpoint}", timeout, payload)
    return json.loads(response) if response else None


def fetch_initial_data(url: str, timeout: float = 10) -> dict | None:
    html = fetch_url(url, timeout)
    if not html:
        return None

    match = re.search(r"ytInitialData\s*=\s*({.+?});</script>", html)
    if not match:
        return None
    try:
        return json.loads(match.group(1))
    except json.JSONDecodeError:
        return None


def find_all(data, key: str) -> Iterator:
    if isinstance(data, dict):
        for name, value in data.items():
            if name == key:
                yield value
            else:
                yield from find_all(value, key)
    elif isinstance(data, list):
        for item in data:
            yield from find_all(item, key)


def find_first(data, key: str, default=None):
    return next(find_all(data, key), default)


def continuation_token(data) -> str | None:
    for renderer_name in ("continuationItemRenderer", "continuationItemViewModel"):
        for renderer in find_all(data, renderer_name):
            command = find_first(renderer, "continuationCommand", {})
            token = find_first(command, "token")
            if token:
                return token
    return None


def text(data) -> str:
    if isinstance(data, str):
        return data
    if not isinstance(data, dict):
        return ""
    if "runs" in data:
        return "".join(run.get("text", "") for run in data["runs"])
    return data.get("simpleText") or data.get("content") or ""


def thumbnails(video_id: str) -> dict:
    base_url = f"https://img.youtube.com/vi/{video_id}"
    return {
        name: {"url": f"{base_url}/{file}.jpg", "width": width, "height": height}
        for name, (file, width, height) in THUMBNAILS.items()
    }


def parse_duration(duration_text: str | None) -> int | None:
    if not duration_text or not re.fullmatch(r"\d+(:\d+){0,2}", duration_text):
        return None

    seconds = 0
    for part in duration_text.split(":"):
        seconds = seconds * 60 + int(part)
    return seconds


def parse_count(count_text: str | None) -> int | None:
    if not count_text:
        return None
    if count_text.lower().startswith("no "):
        return 0

    match = re.search(r"([\d.,]+)\s*([KMB]?)", count_text)
    if not match:
        return None

    number, suffix = match.groups()
    multiplier = {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}[suffix]
    if suffix:
        return int(float(number.replace(",", "")) * multiplier)
    return int(number.replace(",", "").replace(".", ""))


def parse_date(date_text: str | None) -> int | None:
    if not date_text:
        return None
    return int(datetime.fromisoformat(date_text).timestamp())


def channel_link(runs_owner: dict) -> dict:
    runs = runs_owner.get("runs") or [{}]
    browse_id = find_first(runs[0], "browseId")
    info = {"channel_name": runs[0].get("text", "")}
    if browse_id:
        info["channel_id"] = browse_id
        info["channel_url"] = f"https://www.youtube.com/channel/{browse_id}"
    return info


def video_summary(renderer: dict) -> dict:
    video_id = renderer["videoId"]
    duration = text(renderer.get("lengthText")) or text(
        find_first(renderer.get("thumbnailOverlays", []), "text")
    )
    views_text = text(renderer.get("viewCountText"))
    badges = [text(badge) for badge in find_all(renderer.get("badges", []), "label")]
    owner = renderer.get("ownerText") or renderer.get("shortBylineText") or {}

    summary = {
        "video_id": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "thumbnails": thumbnails(video_id),
        "title": text(renderer.get("title")),
        "duration": duration or None,
        "duration_seconds": parse_duration(duration),
        "views_text": views_text or None,
        "views": parse_count(views_text),
        "published_time": text(renderer.get("publishedTimeText")) or None,
        "description_snippet": text(
            renderer.get("descriptionSnippet")
            or find_first(renderer.get("detailedMetadataSnippets", []), "snippetText")
        ) or None,
        "badges": badges,
        "is_live": any("LIVE" in badge for badge in badges),
        **channel_link(owner),
    }
    if "index" in renderer:
        summary["index"] = text(renderer["index"])
    return summary


def lockup_summary(lockup: dict) -> dict:
    video_id = lockup["contentId"]
    metadata = find_first(lockup["metadata"], "lockupMetadataViewModel", {})
    rows = find_all(metadata, "metadataParts")
    parts = [text(part.get("text")) for row in rows for part in row]
    badge = find_first(lockup.get("contentImage", {}), "thumbnailBadgeViewModel", {})
    duration = badge.get("text")
    views_text = next((part for part in parts if part.endswith("views")), None)
    browse_id = find_first(metadata.get("metadata", {}), "browseId")

    summary = {
        "video_id": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "thumbnails": thumbnails(video_id),
        "title": text(metadata.get("title")),
        "duration": duration or None,
        "duration_seconds": parse_duration(duration),
        "views_text": views_text,
        "views": parse_count(views_text),
        "published_time": next((part for part in parts if part.endswith("ago")), None),
        "channel_name": parts[0] if parts and parts[0] != views_text else None,
    }
    if browse_id:
        summary["channel_id"] = browse_id
        summary["channel_url"] = f"https://www.youtube.com/channel/{browse_id}"
    return summary


def collect_videos(data) -> list[dict]:
    videos = {}
    for renderer_name in VIDEO_RENDERERS:
        for renderer in find_all(data, renderer_name):
            if "videoId" in renderer:
                videos.setdefault(renderer["videoId"], video_summary(renderer))

    for lockup in find_all(data, "lockupViewModel"):
        if lockup.get("contentType") == "LOCKUP_CONTENT_TYPE_VIDEO":
            videos.setdefault(lockup["contentId"], lockup_summary(lockup))
    return list(videos.values())
