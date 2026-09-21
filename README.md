# ytbpy

Lightweight YouTube scraper. No API key, no dependencies, Python 3.10+.

```bash
pip install ytbpy
```

## Usage

```python
from ytbpy import channel, playlist, search, video

info = video.get_video_info("https://youtu.be/rZ6luwT8kuc")
print(info["title"], info["views_count"], info["duration_seconds"])

print(video.get_video_info_oembed("rZ6luwT8kuc")["title"])

for related in video.get_related_videos("rZ6luwT8kuc"):
    print(related["title"])

for result in search.search_youtube("python tutorial", max_results=5)["results"]:
    print(result["title"], result["url"])

playlist_info = playlist.get_playlist_info("PLOU2XLYxmsIJQPs-2nnII-n59vYoxKsmq")
print(playlist_info["title"], playlist_info["video_count"])

channel_info = channel.get_channel_info("@GoogleDevelopers", max_videos=5)
print(channel_info["title"], channel_info["subscriber_count_approximate"])
```

## API

| Function | Input | Returns |
| --- | --- | --- |
| `video.get_video_info` | video URL or id | details, dates, likes, keywords, formats |
| `video.get_video_info_oembed` | video URL or id | title, author |
| `video.get_related_videos` | video URL or id | list of videos |
| `search.search_youtube` | query, `max_results=10` | `results` list, `pages_fetched` |
| `playlist.get_playlist_info` | playlist URL or id, `max_results=50` | metadata, `videos` |
| `channel.get_channel_info` | id, `@handle`, username or URL | metadata, `videos` |
| `channel.get_channel_videos` | same, `max_results=50` | `videos` |

Every function accepts `timeout` (seconds, default 10). Failures return
`{"error": "..."}`; `get_related_videos` returns `[]`.

Video entries share one shape: `video_id`, `url`, `title`, `thumbnails`, `duration`,
`duration_seconds`, `views`, `views_text`, `published_time`, `channel_name`,
`channel_id`, `channel_url`.

## Publishing

Publishing a GitHub release uploads to PyPI via trusted publishing.

## License

[Apache-2.0](LICENSE)
