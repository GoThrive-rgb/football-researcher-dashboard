import feedparser
import re

QUERIES = [
    "football soccer premier league transfer",
    "champions league UEFA football",
    "football match result today",
]

def fetch():
    results = []
    seen = set()

    for query in QUERIES:
        url = f"https://news.google.com/rss/search?q={query.replace(' ', '+')}&hl=en-US&gl=US&ceid=US:en"
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:15]:
                title = re.sub(r"<[^>]+>", "", entry.get("title", "")).strip()
                # Strip trailing " - Source Name"
                title = re.sub(r"\s+-\s+[\w\s]{2,30}$", "", title).strip()
                if not title or len(title) < 6 or title in seen:
                    continue
                seen.add(title)
                results.append({
                    "topic": title,
                    "url": entry.get("link", ""),
                    "source": "Google News",
                    "score": 5,
                    "published": entry.get("published", ""),
                })
        except Exception as e:
            results.append({"topic": f"Google News error: {e}", "source": "Google News", "score": 0, "url": ""})

    return results
