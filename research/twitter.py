import requests
import re

SKIP_TAGS = {
    "#football", "#soccer", "#the", "#a", "#i", "#amp",
    "#and", "#in", "#of", "#rt", "#on", "#to", "#is",
}

QUERIES = [
    '(football OR soccer OR "premier league") -is:retweet lang:en',
    '("champions league" OR "world cup" OR transfer) football -is:retweet lang:en',
]


def fetch(bearer_token: str):
    if not bearer_token:
        return [{
            "topic": "Twitter: Add TWITTER_BEARER_TOKEN to .env to enable this source",
            "source": "Twitter", "score": 0,
            "url": "https://developer.twitter.com",
        }]

    headers = {"Authorization": f"Bearer {bearer_token}"}
    all_tweets = []

    for query in QUERIES:
        params = {
            "query": query,
            "max_results": 100,
            "sort_order": "relevancy",
            "tweet.fields": "public_metrics,text,created_at",
        }
        try:
            resp = requests.get(
                "https://api.twitter.com/2/tweets/search/recent",
                headers=headers, params=params, timeout=15,
            )
            data = resp.json()
            if "errors" in data or "error" in data:
                msg = (data.get("errors") or [{}])[0].get("message", data.get("error", "Unknown"))
                return [{"topic": f"Twitter API error: {msg}", "source": "Twitter", "score": 0, "url": ""}]
            all_tweets.extend(data.get("data", []))
        except Exception as e:
            return [{"topic": f"Twitter error: {e}", "source": "Twitter", "score": 0, "url": ""}]

    if not all_tweets:
        return [{"topic": "Twitter: No tweets returned", "source": "Twitter", "score": 0, "url": ""}]

    # Count hashtag occurrences
    tag_counts: dict[str, int] = {}
    for tweet in all_tweets:
        tags = re.findall(r"#[a-zA-Z]\w*", tweet.get("text", ""))
        for tag in tags:
            t = tag.lower()
            if t not in SKIP_TAGS and len(t) > 3:
                tag_counts[t] = tag_counts.get(t, 0) + 1

    results = []

    # Top trending hashtags
    for tag, count in sorted(tag_counts.items(), key=lambda x: -x[1])[:12]:
        results.append({
            "topic": tag.replace("#", "").replace("_", " "),
            "url": f"https://twitter.com/search?q={tag}",
            "source": "Twitter",
            "score": count * 3,
        })

    # Top engaged tweets as topic seeds
    def engagement(t):
        m = t.get("public_metrics", {})
        return m.get("like_count", 0) + m.get("retweet_count", 0) * 2

    for tweet in sorted(all_tweets, key=engagement, reverse=True)[:6]:
        text = re.sub(r"https?://\S+", "", tweet.get("text", "")).strip()[:80]
        if text:
            results.append({
                "topic": text,
                "url": f"https://twitter.com/i/web/status/{tweet.get('id', '')}",
                "source": "Twitter Hot",
                "score": engagement(tweet),
            })

    return results
