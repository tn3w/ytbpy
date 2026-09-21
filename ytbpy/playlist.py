import re
from urllib.parse import parse_qs, urlparse

from .utils import (
    collect_videos,
    continuation_token,
    fetch_initial_data,
    find_first,
    innertube,
    parse_count,
    text,
)

MAX_PAGES = 20
PLAYLIST_ID_PATTERN = re.compile(r"(PL|UU|LL|FL|RD|OL)[A-Za-z0-9_-]+")


def extract_playlist_id(url_or_id: str) -> str | None:
    if not url_or_id:
        return None
    if PLAYLIST_ID_PATTERN.fullmatch(url_or_id):
        return url_or_id

    url = urlparse(url_or_id)
    if not url.netloc.endswith("youtube.com"):
        return None
    return parse_qs(url.query).get("list", [None])[0]



def parse_metadata(page: dict) -> dict:
    primary = find_first(page, "playlistSidebarPrimaryInfoRenderer", {})
    header = find_first(page, "playlistHeaderRenderer", {})
    owner = find_first(page, "videoOwnerRenderer", {})
    stats = [text(stat) for stat in primary.get("stats", [])]

    metadata = {
        "title": text(primary.get("title")) or text(header.get("title")),
        "description": text(primary.get("description"))
        or text(header.get("description")),
        "privacy": text(primary.get("privacyText")) or None,
        "thumbnails": find_first(primary.get("thumbnailRenderer", {}), "thumbnails"),
        "owner": text(owner.get("title")) or None,
    }
    for stat in stats:
        if "video" in stat.lower():
            metadata["video_count"] = parse_count(stat)
        elif "view" in stat.lower():
            metadata["view_count"] = parse_count(stat)
        elif "updated" in stat.lower():
            metadata["last_updated"] = stat
    return metadata


def get_playlist_info(url_or_id: str, max_results: int = 50, timeout: float = 10) -> dict:
    playlist_id = extract_playlist_id(url_or_id)
    if not playlist_id:
        return {"error": "Invalid YouTube playlist ID or URL"}

    playlist_url = f"https://www.youtube.com/playlist?list={playlist_id}"
    page = fetch_initial_data(playlist_url, timeout)
    if not page:
        return {"error": "Failed to fetch playlist data"}

    videos = collect_videos(page)
    pages_fetched = 1
    token = continuation_token(page)

    while token and len(videos) < max_results and pages_fetched < MAX_PAGES:
        next_page = innertube("browse", timeout, continuation=token)
        if not next_page:
            break
        videos.extend(collect_videos(next_page))
        token = continuation_token(next_page)
        pages_fetched += 1

    videos = videos[:max_results]
    return {
        "playlist_id": playlist_id,
        "playlist_url": playlist_url,
        **parse_metadata(page),
        "videos_count": len(videos),
        "pages_fetched": pages_fetched,
        "videos": videos,
    }
