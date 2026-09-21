from urllib.parse import quote_plus

from .utils import (
    collect_videos,
    continuation_token,
    fetch_initial_data,
    innertube,
)

MAX_PAGES = 10



def search_youtube(query: str, max_results: int = 10, timeout: float = 10) -> dict:
    if not query:
        return {"error": "No search query provided"}

    search_url = f"https://www.youtube.com/results?search_query={quote_plus(query)}"
    page = fetch_initial_data(search_url, timeout)
    if not page:
        return {"error": "Failed to fetch search results"}

    results = collect_videos(page)
    pages_fetched = 1
    token = continuation_token(page)

    while token and len(results) < max_results and pages_fetched < MAX_PAGES:
        page = innertube("search", timeout, continuation=token)
        if not page:
            break
        results.extend(collect_videos(page))
        token = continuation_token(page)
        pages_fetched += 1

    return {
        "query": query,
        "results_count": min(len(results), max_results),
        "pages_fetched": pages_fetched,
        "results": results[:max_results],
    }
