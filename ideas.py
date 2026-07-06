import re

# ── Category detection ────────────────────────────────────────────────────────

CATEGORIES = {
    "Funny / Reaction": [
        "funny", "fail", "fails", "blunder", "hilarious", "crazy", "reaction",
        "shocking", "unbelievable", "wtf", "embarrassing", "mistake", "prank",
        "awkward", "celebration gone wrong", "red card", "angry",
    ],
    "Highlights": [
        "goal", "goals", "highlight", "highlights", "best", "skill", "skills",
        "save", "saves", "assist", "assists", "hat trick", "brace", "volley",
        "freekick", "free kick", "bicycle kick", "overhead kick", "debut",
    ],
    "Transfer News": [
        "transfer", "sign", "signing", "deal", "move", "contract", "bid",
        "fee", "loan", "release", "linked", "target", "negotiation", "rumour",
        "rumor", "window", "done deal", "official",
    ],
    "Match Coverage": [
        "vs", "v ", " vs ", "match", "game", "derby", "final", "fixture",
        "preview", "result", "score", "lineup", "team news", "semi", "quarter",
        "elimination", "knockouts", "group stage",
    ],
    "Opinion / Analysis": [],  # default fallback
}

TEMPLATES = {
    "Funny / Reaction": [
        "😂 Nobody Expected {topic} to Go Like This",
        "This {topic} Moment Will Make You CRINGE 😬",
        "{topic} Reaction: Football Twitter Can't Stop Laughing",
        "The Most EMBARRASSING {topic} You'll See This Week",
        "POV: You Witness {topic} Live 😂 #footballshorts",
    ],
    "Highlights": [
        "🔥 {topic} — Best Bits in 60 Seconds",
        "This {topic} Moment Broke the Internet",
        "{topic}: Why Everyone is Replaying This",
        "The {topic} Clip That Has Football Fans Going CRAZY",
        "Was This the Best {topic} You've Seen? 👀",
    ],
    "Transfer News": [
        "🚨 BREAKING: {topic} — What We Know So Far",
        "{topic}: The Transfer Story Nobody Saw Coming",
        "Inside the {topic} Deal — Full Story in 60s",
        "Why {topic} Changes EVERYTHING This Season",
        "{topic} CONFIRMED? Here's What's Really Happening",
    ],
    "Match Coverage": [
        "⚽ {topic} — Every Key Moment in 60 Seconds",
        "The {topic} Moment That Decided Everything",
        "What REALLY Happened in {topic}",
        "{topic}: Breakdown of the Biggest Moments",
        "Rating Every Decision in {topic} 🔴🟡",
    ],
    "Opinion / Analysis": [
        "Hot Take: {topic} Is More Important Than You Think",
        "The TRUTH About {topic} Nobody Will Say",
        "{topic} Explained in Under a Minute 🔥",
        "My HONEST Opinion on {topic} (Football Shorts)",
        "5 Things {topic} Tells Us About Football Right Now",
    ],
}

HOOKS = {
    "Funny / Reaction":   "Wait until you see what happened with {topic}... 😂",
    "Highlights":         "This {topic} clip has been replayed thousands of times...",
    "Transfer News":      "The {topic} story just got a lot more interesting...",
    "Match Coverage":     "You won't believe how {topic} played out...",
    "Opinion / Analysis": "Everyone's wrong about {topic} — here's why...",
}

THUMBNAILS = {
    "Funny / Reaction":   'Shocked/laughing face + "{TOPIC}" in red text',
    "Highlights":         'Action freeze frame + "{TOPIC}" bold overlay',
    "Transfer News":      'Player photo + "BREAKING" banner + club badges',
    "Match Coverage":     'Match scoreline graphic + "{TOPIC}" highlight',
    "Opinion / Analysis": 'Face cam with pointing gesture + "{TOPIC}" text',
}


def _categorize(topic: str) -> str:
    t = topic.lower()
    for cat, keywords in CATEGORIES.items():
        if any(kw in t for kw in keywords):
            return cat
    return "Opinion / Analysis"


def _clean_tag(topic: str) -> str:
    return re.sub(r"[^a-z0-9]", "", topic.lower())[:20]


def _opportunity_label(final_score: float, n_sources: int, from_channel: bool) -> tuple[str, str]:
    """Return (label, css_class) based on performance and competition."""
    if from_channel and n_sources == 1 and final_score > 30:
        return "🟢 Opportunity", "opportunity"
    if final_score > 200 or n_sources >= 3:
        return "🔴 Oversaturated", "oversaturated"
    if final_score > 80 or n_sources >= 2:
        return "🟡 Trending", "trending"
    if from_channel:
        return "🟢 Opportunity", "opportunity"
    return "⚪ Rising", "rising"


def generate(ranked_topics: list[dict]) -> list[dict]:
    ideas = []
    template_idx: dict[str, int] = {cat: 0 for cat in TEMPLATES}

    for i, t in enumerate(ranked_topics[:18]):
        topic = t["topic"]
        sources = t.get("sources", [])
        score = t.get("final_score", 0)
        n_sources = len(sources)
        from_channel = "YouTube Channel" in sources

        category = _categorize(topic)
        tmpl_list = TEMPLATES[category]
        tmpl_i = template_idx[category] % len(tmpl_list)
        template_idx[category] += 1

        title = tmpl_list[tmpl_i].replace("{topic}", topic)
        hook = HOOKS[category].replace("{topic}", topic)
        thumbnail = THUMBNAILS[category].replace("{TOPIC}", topic[:25].upper())

        tag = _clean_tag(topic)
        opp_label, opp_class = _opportunity_label(score, n_sources, from_channel)

        # Channel stats if available
        channel_info = t.get("channel_info", {})
        views = channel_info.get("views", 0)
        vsr = channel_info.get("vsr", 0)
        channel_name = channel_info.get("channel", "")

        ideas.append({
            "rank": i + 1,
            "topic": topic,
            "category": category,
            "sources": sources,
            "source_count": n_sources,
            "heat_score": round(score, 1),
            "cross_platform": n_sources > 1,
            "from_channel": from_channel,
            "opportunity_label": opp_label,
            "opportunity_class": opp_class,
            "youtube_title": title,
            "thumbnail": thumbnail,
            "hook_line": hook,
            "hashtags": f"#football #soccer #{tag} #footballshorts #trending #fyp",
            "video_length": "45-60 seconds",
            "format": "Face cam + text overlay" if score > 50 or from_channel else "Text + stock footage",
            "channel_proof": f"{views:,} views on {channel_name}" if views and channel_name else "",
            "vsr_proof": f"VSR {vsr:.1%} (above average)" if vsr > 0.1 else "",
            "urls": t.get("urls", [])[:2],
        })

    return ideas
