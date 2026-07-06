import time

FOOTBALL_KWS = [
    "football", "soccer", "fifa", "premier league", "champions league",
    "world cup", "bundesliga", "la liga", "serie a", "ligue 1",
    "messi", "ronaldo", "mbappe", "haaland", "transfer", "goal",
    "match", "derby", "fixture", "fc ", " fc", " united", " city",
    "arsenal", "liverpool", "barcelona", "real madrid", "chelsea",
    "manchester", "juventus", "psg", "tottenham", "dortmund",
    "atletico", "milan", "ajax", "celtic", "rangers", "manager",
    "coach", "stadium", "goalkeeper", "striker", "midfielder",
]


def _is_football(text: str) -> bool:
    t = text.lower()
    return any(kw in t for kw in FOOTBALL_KWS)


def fetch():
    results = []
    try:
        from pytrends.request import TrendReq

        pt = TrendReq(hl="en-US", tz=0, timeout=(10, 25), retries=2, backoff_factor=0.5)

        # Daily trending searches — filter for football
        try:
            trending = pt.trending_searches(pn="united_states")
            for topic in trending[0].tolist():
                if _is_football(topic):
                    results.append({
                        "topic": topic,
                        "url": f"https://trends.google.com/trends/explore?q={topic.replace(' ', '+')}",
                        "source": "Google Trends",
                        "score": 20,
                    })
        except Exception:
            pass

        time.sleep(1)

        # Related rising topics for "football"
        try:
            pt.build_payload(["football"], timeframe="now 1-d", geo="")
            related = pt.related_topics()
            rising = related.get("football", {}).get("rising")
            if rising is not None and not rising.empty:
                for _, row in rising.head(10).iterrows():
                    t = str(row.get("topic_title", "")).strip()
                    if t:
                        results.append({
                            "topic": t,
                            "url": f"https://trends.google.com/trends/explore?q={t.replace(' ', '+')}",
                            "source": "Google Trends Rising",
                            "score": min(int(row.get("value", 10)), 100),
                        })
        except Exception:
            pass

        time.sleep(1)

        # Related queries for "football"
        try:
            pt.build_payload(["football"], timeframe="now 1-d", geo="")
            queries = pt.related_queries()
            rising_q = queries.get("football", {}).get("rising")
            if rising_q is not None and not rising_q.empty:
                for _, row in rising_q.head(10).iterrows():
                    q = str(row.get("query", "")).strip()
                    if q and _is_football(q):
                        results.append({
                            "topic": q,
                            "url": f"https://trends.google.com/trends/explore?q={q.replace(' ', '+')}",
                            "source": "Google Trends Query",
                            "score": min(int(row.get("value", 5)), 100),
                        })
        except Exception:
            pass

    except ImportError:
        results.append({
            "topic": "Google Trends: install pytrends (pip install pytrends)",
            "source": "Google Trends", "score": 0, "url": "",
        })
    except Exception as e:
        results.append({
            "topic": f"Google Trends error: {e}",
            "source": "Google Trends", "score": 0, "url": "",
        })

    return results
