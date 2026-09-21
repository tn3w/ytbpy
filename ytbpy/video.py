import json
import re
from urllib.parse import parse_qs, urlparse

from .utils import (
    collect_videos,
    fetch_url,
    innertube,
    parse_count,
    parse_date,
    thumbnails,
)

VIDEO_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{11}")


def extract_video_id(url_or_id: str) -> str | None:
    if not url_or_id:
        return None
    if VIDEO_ID_PATTERN.fullmatch(url_or_id):
        return url_or_id

    url = urlparse(url_or_id)
    path_parts = url.path.strip("/").split("/")
    candidate = None
    if url.netloc.endswith("youtu.be"):
        candidate = path_parts[0]
    elif url.netloc.endswith("youtube.com"):
        if path_parts[0] == "watch":
            candidate = parse_qs(url.query).get("v", [None])[0]
        elif path_parts[0] in ("embed", "shorts", "live") and len(path_parts) > 1:
            candidate = path_parts[1]

    if candidate and VIDEO_ID_PATTERN.fullmatch(candidate):
        return candidate
    return None


def parse_format(stream: dict) -> dict:
    duration_ms = stream.get("approxDurationMs")
    content_length = stream.get("contentLength")
    return {
        "itag": stream.get("itag"),
        "url": stream.get("url"),
        "mime_type": stream.get("mimeType"),
        "width": stream.get("width"),
        "height": stream.get("height"),
        "quality": stream.get("quality"),
        "quality_label": stream.get("qualityLabel"),
        "bitrate": stream.get("bitrate"),
        "content_length": int(content_length) if content_length else None,
        "duration_seconds": int(duration_ms) / 1000 if duration_ms else None,
    }


def get_video_info(url_or_id: str, timeout: float = 10) -> dict:
    video_id = extract_video_id(url_or_id)
    if not video_id:
        return {"error": "Invalid YouTube video ID or URL"}

    player = innertube("player", timeout, videoId=video_id)
    if not player or "videoDetails" not in player:
        return {"error": "Failed to fetch video information"}

    details = player["videoDetails"]
    microformat = player.get("microformat", {}).get("playerMicroformatRenderer", {})
    length_seconds = int(details.get("lengthSeconds", 0))
    streams = player.get("streamingData", {}).get("formats", [])

    return {
        "video_id": video_id,
        "thumbnails": thumbnails(video_id),
        "title": details.get("title"),
        "duration_seconds": length_seconds,
        "views_count": int(details.get("viewCount", 0)),
        "description": details.get("shortDescription"),
        "channel_id": details.get("channelId"),
        "author_name": details.get("author"),
        "is_live": details.get("isLiveContent", False),
        "is_private": details.get("isPrivate", False),
        "keywords": details.get("keywords", []),
        "publish_date": parse_date(microformat.get("publishDate")),
        "upload_date": parse_date(microformat.get("uploadDate")),
        "category": microformat.get("category"),
        "family_friendly": microformat.get("isFamilySafe", False),
        "available_countries": microformat.get("availableCountries", []),
        "likes_count": parse_count(microformat.get("likeCount")),
        "formats": [parse_format(stream) for stream in streams],
    }


def get_video_info_oembed(url_or_id: str, timeout: float = 10) -> dict:
    video_id = extract_video_id(url_or_id)
    if not video_id:
        return {"error": "Invalid YouTube video ID or URL"}

    oembed_url = (
        "https://www.youtube.com/oembed?format=json"
        f"&url=https://www.youtube.com/watch?v={video_id}"
    )
    response = fetch_url(oembed_url, timeout)
    if not response:
        return {"error": "Failed to fetch video information"}

    oembed = json.loads(response)
    return {
        "video_id": video_id,
        "thumbnails": thumbnails(video_id),
        "title": oembed.get("title"),
        "author_name": oembed.get("author_name"),
        "author_url": oembed.get("author_url"),
    }


def get_related_videos(url_or_id: str, timeout: float = 10) -> list[dict]:
    video_id = extract_video_id(url_or_id)
    if not video_id:
        return []

    watch_next = innertube("next", timeout, videoId=video_id)
    related = collect_videos(watch_next or {})
    return [video for video in related if video["video_id"] != video_id]
