import re
import requests
from datetime import datetime, timezone


def _parse_duration_seconds(iso: str) -> int:
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)


def _days_ago(iso_date: str) -> float:
    try:
        dt = datetime.fromisoformat(iso_date.replace("Z", "+00:00"))
        return (datetime.now(timezone.utc) - dt).total_seconds() / 86400
    except Exception:
        return 999


def resolve_channel_id(handle_or_id: str, api_key: str) -> tuple[str, str, int]:
    """Return (channel_id, channel_name, subscriber_count)."""
    # Already a channel ID
    if handle_or_id.startswith("UC"):
        resp = requests.get("https://www.googleapis.com/youtube/v3/channels", params={
            "part": "snippet,statistics", "id": handle_or_id, "key": api_key,
        }, timeout=10)
        items = resp.json().get("items", [])
        if items:
            return (items[0]["id"],
                    items[0]["snippet"]["title"],
                    int(items[0]["statistics"].get("subscriberCount", 0)))
        return handle_or_id, handle_or_id, 0

    handle = handle_or_id.lstrip("@")
    resp = requests.get("https://www.googleapis.com/youtube/v3/channels", params={
        "part": "snippet,statistics", "forHandle": handle, "key": api_key,
    }, timeout=10)
    items = resp.json().get("items", [])
    if items:
        return (items[0]["id"],
                items[0]["snippet"]["title"],
                int(items[0]["statistics"].get("subscriberCount", 0)))
    return "", "", 0


def fetch_channel_shorts(channel_handle: str, api_key: str, max_videos: int = 30) -> list[dict]:
    """Return recent Shorts from a channel with view stats."""
    if not api_key:
        return []

    channel_id, channel_name, subscribers = resolve_channel_id(channel_handle, api_key)
    if not channel_id:
        return [{"error": f"Channel not found: {channel_handle}"}]

    # Get uploads playlist ID
    resp = requests.get("https://www.googleapis.com/youtube/v3/channels", params={
        "part": "contentDetails", "id": channel_id, "key": api_key,
    }, timeout=10)
    items = resp.json().get("items", [])
    if not items:
        return []
    uploads_id = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]

    # Get recent uploads
    resp = requests.get("https://www.googleapis.com/youtube/v3/playlistItems", params={
        "part": "snippet", "playlistId": uploads_id,
        "maxResults": max_videos, "key": api_key,
    }, timeout=10)
    playlist_items = resp.json().get("items", [])
    video_ids = [i["snippet"]["resourceId"]["videoId"] for i in playlist_items]

    if not video_ids:
        return []

    # Get full video details (duration + stats)
    resp = requests.get("https://www.googleapis.com/youtube/v3/videos", params={
        "part": "snippet,statistics,contentDetails",
        "id": ",".join(video_ids), "key": api_key,
    }, timeout=10)
    videos = resp.json().get("items", [])

    shorts = []
    for v in videos:
        duration_s = _parse_duration_seconds(v["contentDetails"]["duration"])
        title = v["snippet"].get("title", "")
        # Shorts = under 61 seconds OR has #shorts tag
        is_short = duration_s <= 61 or "#shorts" in title.lower() or "#short" in title.lower()
        if not is_short:
            continue

        stats = v.get("statistics", {})
        views = int(stats.get("viewCount", 0))
        likes = int(stats.get("likeCount", 0))
        age_days = _days_ago(v["snippet"].get("publishedAt", ""))

        # View-to-subscriber ratio: how well this Short performed vs channel size
        vsr = round(views / max(subscribers, 1), 4)

        # Recency bonus: newer = more relevant signal
        recency_score = max(0, 14 - age_days) / 14  # 1.0 = today, 0 = 2 weeks ago

        shorts.append({
            "video_id": v["id"],
            "title": title,
            "url": f"https://www.youtube.com/shorts/{v['id']}",
            "channel": channel_name,
            "channel_handle": channel_handle,
            "subscribers": subscribers,
            "views": views,
            "likes": likes,
            "vsr": vsr,
            "age_days": round(age_days, 1),
            "recency_score": round(recency_score, 3),
            "performance_score": round(vsr * 100 * recency_score, 2),
            "source": "YouTube Channel",
            "score": round(vsr * 100 * recency_score * 10),
        })

    # Sort by performance (high vsr + recent)
    shorts.sort(key=lambda x: -x["performance_score"])
    return shorts
