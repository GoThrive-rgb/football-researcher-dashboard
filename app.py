import json
import os
import threading
from datetime import datetime

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

load_dotenv()

app = Flask(__name__)

# ── config ───────────────────────────────────────────────────────────────────
YOUTUBE_API_KEY    = os.getenv("YOUTUBE_API_KEY", "")
INSTAGRAM_USERNAME = os.getenv("INSTAGRAM_USERNAME", "")
INSTAGRAM_PASSWORD = os.getenv("INSTAGRAM_PASSWORD", "")
DAILY_HOUR         = int(os.getenv("DAILY_HOUR", "7"))
CRON_SECRET        = os.getenv("CRON_SECRET", "")

IS_VERCEL = bool(os.getenv("VERCEL", ""))

_tmp = "/tmp" if IS_VERCEL else os.path.dirname(__file__)
DATA_FILE     = os.path.join(_tmp, "latest_results.json")
CHANNELS_FILE = os.path.join(_tmp, "channels.json")

if not IS_VERCEL:
    os.makedirs(os.path.join(os.path.dirname(__file__), "data"), exist_ok=True)
    DATA_FILE = os.path.join(os.path.dirname(__file__), "data", "latest_results.json")

# Seed channels.json into /tmp on Vercel from the committed copy
_committed_channels = os.path.join(os.path.dirname(__file__), "channels.json")
if IS_VERCEL and not os.path.exists(CHANNELS_FILE) and os.path.exists(_committed_channels):
    import shutil
    shutil.copy(_committed_channels, CHANNELS_FILE)
elif not IS_VERCEL:
    CHANNELS_FILE = _committed_channels

# ── shared state ─────────────────────────────────────────────────────────────
_status = {"running": False, "last_run": None, "error": None, "progress": ""}
_status_lock = threading.Lock()


def _set_status(**kwargs):
    with _status_lock:
        _status.update(kwargs)


# ── channels helpers ──────────────────────────────────────────────────────────

def _load_channels() -> list[dict]:
    path = CHANNELS_FILE if os.path.exists(CHANNELS_FILE) else _committed_channels
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f).get("channels", [])
    except Exception:
        return []


def _save_channels(channels: list[dict]):
    with open(CHANNELS_FILE, "w", encoding="utf-8") as f:
        json.dump({"channels": channels}, f, indent=2)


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
            topic_map[key] = {
                "topic": topic,
                "sources": set(),
                "total_score": 0,
                "urls": [],
                "channel_info": {},
            }

        topic_map[key]["sources"].add(item.get("source", "Unknown"))
        topic_map[key]["total_score"] += score
        if item.get("url"):
            topic_map[key]["urls"].append(item["url"])

        # Attach channel stats to the best-performing channel item
        if item.get("source") == "YouTube Channel" and item.get("views", 0) > topic_map[key]["channel_info"].get("views", 0):
            topic_map[key]["channel_info"] = {
                "views": item.get("views", 0),
                "vsr": item.get("vsr", 0),
                "channel": item.get("channel", ""),
            }

    ranked = []
    for data in topic_map.values():
        n = len(data["sources"])
        # Cross-platform bonus; channel data gets extra weight
        channel_bonus = 1.5 if "YouTube Channel" in data["sources"] else 1.0
        final_score = data["total_score"] * (n ** 1.3) * channel_bonus
        ranked.append({
            "topic": data["topic"],
            "sources": sorted(data["sources"]),
            "source_count": n,
            "total_score": round(data["total_score"], 1),
            "final_score": round(final_score, 1),
            "urls": data["urls"][:3],
            "channel_info": data["channel_info"],
        })

    ranked.sort(key=lambda x: -x["final_score"])
    return ranked[:30]


# ── core research ─────────────────────────────────────────────────────────────

def run_research():
    from research import google_news, google_trends, youtube, instagram
    from research.youtube_channels import fetch_channel_shorts
    import ideas

    _set_status(running=True, error=None, progress="Starting…")
    all_items: list[dict] = []
    source_counts: dict[str, int] = {}

    # Standard sources
    standard_sources = [
        ("Google News",    lambda: google_news.fetch()),
        ("Google Trends",  lambda: google_trends.fetch()),
        ("YouTube Shorts", lambda: youtube.fetch(YOUTUBE_API_KEY)),
        ("Instagram",      lambda: instagram.fetch(INSTAGRAM_USERNAME, INSTAGRAM_PASSWORD)),
    ]

    try:
        for name, fn in standard_sources:
            _set_status(progress=f"Researching {name}…")
            items = fn()
            all_items.extend(items)
            source_counts[name] = len([i for i in items if i.get("score", 0) > 0])

        # Channel research
        channels = _load_channels()
        channel_items: list[dict] = []
        if YOUTUBE_API_KEY and channels:
            for ch in channels:
                handle = ch.get("handle", "")
                if not handle:
                    continue
                _set_status(progress=f"Researching channel {handle}…")
                shorts = fetch_channel_shorts(handle, YOUTUBE_API_KEY, max_videos=30)
                for s in shorts:
                    if s.get("error"):
                        continue
                    # Use the video title as the topic
                    channel_items.append({
                        "topic": s["title"],
                        "source": "YouTube Channel",
                        "score": s.get("score", 1),
                        "url": s["url"],
                        "views": s.get("views", 0),
                        "vsr": s.get("vsr", 0),
                        "channel": s.get("channel", handle),
                    })
            all_items.extend(channel_items)
            source_counts["YouTube Channels"] = len([i for i in channel_items if i.get("score", 0) > 0])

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
            "channels_researched": [ch["handle"] for ch in channels],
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
    channels = _load_channels()
    return render_template("index.html", results=results, status=_status,
                           channels=channels, is_vercel=IS_VERCEL)


@app.route("/research", methods=["POST"])
def trigger_research():
    if IS_VERCEL:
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


@app.route("/api/channels", methods=["GET"])
def get_channels():
    return jsonify(_load_channels())


@app.route("/api/channels", methods=["POST"])
def add_channel():
    data = request.get_json()
    handle = (data.get("handle") or "").strip()
    if not handle:
        return jsonify({"error": "handle required"}), 400
    if not handle.startswith("@"):
        handle = "@" + handle
    channels = _load_channels()
    if any(c["handle"].lower() == handle.lower() for c in channels):
        return jsonify({"error": "Channel already added"}), 409
    label = data.get("label") or handle.lstrip("@")
    channels.append({"handle": handle, "label": label})
    _save_channels(channels)
    return jsonify({"ok": True, "channels": channels})


@app.route("/api/channels/<path:handle>", methods=["DELETE"])
def remove_channel(handle):
    if not handle.startswith("@"):
        handle = "@" + handle
    channels = [c for c in _load_channels() if c["handle"].lower() != handle.lower()]
    _save_channels(channels)
    return jsonify({"ok": True, "channels": channels})


@app.route("/api/cron")
def cron_trigger():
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
