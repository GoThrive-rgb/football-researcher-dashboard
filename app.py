import json
import os
import threading
from datetime import datetime

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

load_dotenv()

app = Flask(__name__)

# ── config ───────────────────────────────────────────────────────────────────
YOUTUBE_API_KEY      = os.getenv("YOUTUBE_API_KEY", "")
TWITTER_BEARER_TOKEN = os.getenv("TWITTER_BEARER_TOKEN", "")
INSTAGRAM_USERNAME   = os.getenv("INSTAGRAM_USERNAME", "")
INSTAGRAM_PASSWORD   = os.getenv("INSTAGRAM_PASSWORD", "")
DAILY_HOUR           = int(os.getenv("DAILY_HOUR", "7"))
CRON_SECRET          = os.getenv("CRON_SECRET", "")

# On Vercel the filesystem is read-only except /tmp
IS_VERCEL = bool(os.getenv("VERCEL", ""))

if IS_VERCEL:
    DATA_FILE = "/tmp/latest_results.json"
else:
    DATA_FILE = os.path.join(os.path.dirname(__file__), "data", "latest_results.json")
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)

# ── shared state (local only — not meaningful on Vercel) ─────────────────────
_status = {"running": False, "last_run": None, "error": None, "progress": ""}
_status_lock = threading.Lock()


def _set_status(**kwargs):
    with _status_lock:
        _status.update(kwargs)


# ── aggregation ──────────────────────────────────────────────────────────────

def _aggregate(all_items: list[dict]) -> list[dict]:
    topic_map: dict[str, dict] = {}

    for item in all_items:
        topic = (item.get("topic") or "").strip()
        score = item.get("score", 0)
        if not topic or len(topic) < 4 or score == 0:
            continue

        key = topic.lower()[:60]
        if key not in topic_map:
            topic_map[key] = {"topic": topic, "sources": set(), "total_score": 0, "urls": []}

        topic_map[key]["sources"].add(item.get("source", "Unknown"))
        topic_map[key]["total_score"] += score
        if item.get("url"):
            topic_map[key]["urls"].append(item["url"])

    ranked = []
    for data in topic_map.values():
        n = len(data["sources"])
        ranked.append({
            "topic": data["topic"],
            "sources": sorted(data["sources"]),
            "source_count": n,
            "total_score": round(data["total_score"], 1),
            "final_score": round(data["total_score"] * (n ** 1.5), 1),
            "urls": data["urls"][:3],
        })

    ranked.sort(key=lambda x: -x["final_score"])
    return ranked[:30]


# ── core research ─────────────────────────────────────────────────────────────

def run_research():
    from research import google_news, google_trends, youtube, twitter, instagram
    import ideas

    _set_status(running=True, error=None, progress="Starting…")

    all_items: list[dict] = []
    source_counts: dict[str, int] = {}

    sources = [
        ("Google News",    lambda: google_news.fetch()),
        ("Google Trends",  lambda: google_trends.fetch()),
        ("YouTube Shorts", lambda: youtube.fetch(YOUTUBE_API_KEY)),
        ("Twitter",        lambda: twitter.fetch(TWITTER_BEARER_TOKEN)),
        ("Instagram",      lambda: instagram.fetch(INSTAGRAM_USERNAME, INSTAGRAM_PASSWORD)),
    ]

    try:
        for name, fn in sources:
            _set_status(progress=f"Researching {name}…")
            items = fn()
            all_items.extend(items)
            source_counts[name] = len([i for i in items if i.get("score", 0) > 0])

        _set_status(progress="Ranking topics…")
        ranked = _aggregate(all_items)

        _set_status(progress="Generating content ideas…")
        content_ideas = ideas.generate(ranked)

        now = datetime.now()
        results = {
            "date": now.strftime("%A, %B %d, %Y"),
            "timestamp": now.isoformat(),
            "total_raw": len(all_items),
            "total_topics": len(ranked),
            "source_counts": source_counts,
            "topics": ranked,
            "ideas": content_ideas,
        }

        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, ensure_ascii=False)

        _set_status(running=False, last_run=now.isoformat(), progress="Done", error=None)
        return results

    except Exception as exc:
        _set_status(running=False, error=str(exc), progress="Failed")
        raise


# ── routes ────────────────────────────────────────────────────────────────────

@app.route("/")
def dashboard():
    results = _load_results()
    return render_template("index.html", results=results, status=_status, is_vercel=IS_VERCEL)


@app.route("/research", methods=["POST"])
def trigger_research():
    if IS_VERCEL:
        # Serverless: run synchronously and return when done
        try:
            run_research()
            return jsonify({"ok": True, "done": True})
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    else:
        with _status_lock:
            if _status["running"]:
                return jsonify({"error": "Research is already running"}), 409
        t = threading.Thread(target=run_research, daemon=True)
        t.start()
        return jsonify({"ok": True, "done": False})


@app.route("/status")
def get_status():
    with _status_lock:
        return jsonify(dict(_status))


@app.route("/api/results")
def api_results():
    return jsonify(_load_results() or {})


@app.route("/api/cron")
def cron_trigger():
    """Vercel Cron endpoint — called daily at 07:00 Amsterdam."""
    auth = request.headers.get("Authorization", "")
    if CRON_SECRET and auth != f"Bearer {CRON_SECRET}":
        return jsonify({"error": "Unauthorized"}), 401
    try:
        run_research()
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


def _load_results():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, encoding="utf-8") as f:
            return json.load(f)
    return None


# ── scheduler (local only) ────────────────────────────────────────────────────

def _start_scheduler():
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        scheduler = BackgroundScheduler(timezone="Europe/Amsterdam")
        scheduler.add_job(run_research, "cron", hour=DAILY_HOUR, minute=0)
        scheduler.start()
        print(f"⏰  Daily research scheduled at {DAILY_HOUR:02d}:00 Amsterdam time")
    except ImportError:
        print("⚠️  APScheduler not installed — daily schedule disabled")


# ── main ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("⚽  Football Researcher starting…")
    print("🌍  Open http://localhost:5000 in your browser")
    _start_scheduler()
    app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)
