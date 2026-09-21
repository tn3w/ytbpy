import re
from urllib.parse import urlparse

from .utils import (
    collect_videos,
    fetch_initial_data,
    find_all,
    find_first,
    parse_count,
    text,
)

CHANNEL_ID_PATTERN = re.compile(r"UC[A-Za-z0-9_-]{22}")


def channel_url(channel_input: str) -> str:
    if CHANNEL_ID_PATTERN.fullmatch(channel_input):
        return f"https://www.youtube.com/channel/{channel_input}"
    if channel_input.startswith("@"):
        return f"https://www.youtube.com/{channel_input}"
    if urlparse(channel_input).netloc:
        return channel_input
    return f"https://www.youtube.com/user/{channel_input}"


def image_sources(data) -> list:
    return find_first(data, "sources") or find_first(data, "thumbnails") or []


def parse_metadata(page: dict) -> dict:
    metadata = find_first(page, "channelMetadataRenderer", {})
    header = find_first(page, "pageHeaderViewModel", {})
    header_rows = find_all(header.get("metadata", {}), "metadataParts")
    header_texts = [text(part.get("text")) for parts in header_rows for part in parts]
    avatars = image_sources(header.get("image")) or image_sources(metadata.get("avatar"))
    banners = image_sources(header.get("banner"))
    vanity_url = metadata.get("vanityChannelUrl", "")
    handle = next((part for part in header_texts if part.startswith("@")), None)
    if not handle and "/@" in vanity_url:
        handle = "@" + vanity_url.split("/@")[-1]

    info = {
        "channel_id": metadata.get("externalId"),
        "title": metadata.get("title") or text(find_first(header, "title")),
        "description": metadata.get("description", ""),
        "handle": handle,
        "vanity_url": vanity_url or None,
        "avatar_thumbnails": avatars,
        "logo_url": avatars[-1]["url"] if avatars else None,
        "banner_thumbnails": banners,
        "banner_url": banners[-1]["url"] if banners else None,
        "keywords": metadata.get("keywords", ""),
        "family_safe": metadata.get("isFamilySafe"),
    }
    for part in header_texts:
        if "subscriber" in part:
            info["subscriber_count_text"] = part
            info["subscriber_count_approximate"] = parse_count(part)
        elif "video" in part:
            info["video_count"] = parse_count(part)
    return info


def get_channel_info(
    channel_input: str,
    include_videos: bool = True,
    max_videos: int = 10,
    timeout: float = 10,
) -> dict:
    if not channel_input:
        return {"error": "No channel provided"}

    url = channel_url(channel_input)
    page = fetch_initial_data(url, timeout)
    if not page:
        return {"error": f"Failed to fetch channel data from {url}"}

    info = parse_metadata(page)
    info["channel_url"] = f"https://www.youtube.com/channel/{info['channel_id']}"
    if include_videos:
        videos_url = f"{info['channel_url']}/videos"
        videos_page = fetch_initial_data(videos_url, timeout) or page
        info["videos"] = collect_videos(videos_page)[:max_videos]
        info["videos_count"] = len(info["videos"])
    return info


def get_channel_videos(
    channel_input: str, max_results: int = 50, timeout: float = 10
) -> dict:
    info = get_channel_info(channel_input, max_videos=max_results, timeout=timeout)
    if "error" in info:
        return info
    return {
        "channel_id": info["channel_id"],
        "channel_title": info["title"],
        "videos_count": info["videos_count"],
        "videos": info["videos"],
    }
