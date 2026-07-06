import requests
import re
from datetime import datetime, timedelta

SEARCH_QUERIES = ["football shorts", "soccer shorts", "premier league shorts", "football goals shorts"]


def _clean_title(title: str) -> str:
    # Strip emojis
    title = re.sub(r"[\U00010000-\U0010ffff]", "", title, flags=re.UNICODE)
    # Strip trailing pipe/bullet separators
    title = re.sub(r"\s*[|•·]\s*.+$", "", title)
    # Strip hashtags
    title = re.sub(r"#\w+", "", title)
    return title.strip()[:100]


def fetch(api_key: str):
    if not api_key:
        return [{
            "topic": "YouTube: Add YOUTUBE_API_KEY to .env to enable this source",
            "source": "YouTube Shorts", "score": 0,
            "url": "https://console.cloud.google.com",
        }]

    published_after = (datetime.utcnow() - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    results = []
    seen_ids = set()

    for query in SEARCH_QUERIES:
        params = {
            "part": "snippet",
            "q": query,
            "type": "video",
            "videoDuration": "short",
            "order": "viewCount",
            "publishedAfter": published_after,
            "maxResults": 25,
            "key": api_key,
        }
        try:
            resp = requests.get(
                "https://www.googleapis.com/youtube/v3/search",
                params=params, timeout=15,
            )
            data = resp.json()

            if "error" in data:
                return [{
                    "topic": f"YouTube API error: {data['error']['message']}",
                    "source": "YouTube Shorts", "score": 0, "url": "",
                }]

            items = data.get("items", [])
            total = len(items)
            for i, item in enumerate(items):
                vid_id = item["id"].get("videoId", "")
                if not vid_id or vid_id in seen_ids:
                    continue
                seen_ids.add(vid_id)
                raw_title = item["snippet"].get("title", "")
                clean = _clean_title(raw_title)
                if not clean:
                    continue
                results.append({
                    "topic": clean,
                    "url": f"https://www.youtube.com/shorts/{vid_id}",
                    "source": "YouTube Shorts",
                    "score": (total - i) * 4,
                    "channel": item["snippet"].get("channelTitle", ""),
                    "published": item["snippet"].get("publishedAt", ""),
                    "original_title": raw_title,
                })
        except Exception as e:
            results.append({
                "topic": f"YouTube error ({query}): {e}",
                "source": "YouTube Shorts", "score": 0, "url": "",
            })

    return results
