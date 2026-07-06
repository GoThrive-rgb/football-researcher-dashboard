import re

TEMPLATES = [
    "🔴 BREAKING: {topic} — Full Story in 60 Seconds",
    "Why EVERYONE is Talking About {topic} Right Now",
    "{topic}: The Moment That Changed Everything",
    "The TRUTH About {topic} Nobody Will Tell You",
    "{topic} Explained in Under a Minute 🔥",
    "Football Twitter EXPLODES Over {topic} 💥",
    "{topic} — My HONEST Hot Take (Football Shorts)",
    "5 Things You MUST Know About {topic} Today",
    "Is {topic} the Biggest Football Story This Week?",
    "Fans REACT to {topic} 😱 (Compilation)",
    "{topic}: Was I RIGHT? (Bold Prediction Check)",
    "The {topic} Story That Will Define This Season",
    "POV: You Just Found Out About {topic} #footballshorts",
    "{topic}: What REALLY Happened Behind the Scenes",
    "Rate This {topic} Situation 1-10 👇 #football",
]

HOOK_LINES = [
    "You won't believe what just happened with {topic}...",
    "Everyone's talking about {topic} and here's why...",
    "This {topic} story is going viral for a reason...",
    "Wait until you hear what happened with {topic}...",
    "The {topic} situation just got way more interesting...",
]

THUMBNAIL_STYLES = [
    'Bold text: "{TOPIC}" + shocked face reaction',
    'Split screen: "{TOPIC}" text vs fan reaction',
    'Red arrow pointing at "{TOPIC}" headline screenshot',
    'Player/club image + bold "{TOPIC}" overlay text',
    'News ticker style with "{TOPIC}" in capital letters',
]


def _clean_tag(topic: str) -> str:
    return re.sub(r"[^a-z0-9]", "", topic.lower())[:20]


def generate(ranked_topics: list[dict]) -> list[dict]:
    ideas = []
    for i, t in enumerate(ranked_topics[:15]):
        topic = t["topic"]
        template = TEMPLATES[i % len(TEMPLATES)]
        hook_tmpl = HOOK_LINES[i % len(HOOK_LINES)]
        thumb_tmpl = THUMBNAIL_STYLES[i % len(THUMBNAIL_STYLES)]

        title = template.replace("{topic}", topic)
        hook = hook_tmpl.replace("{topic}", topic)
        thumbnail = thumb_tmpl.replace("{TOPIC}", topic[:25].upper())

        tag = _clean_tag(topic)
        sources = t.get("sources", [])
        score = t.get("final_score", 0)
        cross = len(sources) > 1

        if score > 200:
            heat = "🔥🔥🔥 VIRAL"
            heat_class = "viral"
        elif cross:
            heat = "🔥🔥 TRENDING"
            heat_class = "trending"
        else:
            heat = "🔥 RISING"
            heat_class = "rising"

        ideas.append({
            "rank": i + 1,
            "topic": topic,
            "sources": sources,
            "source_count": len(sources),
            "heat_score": round(score, 1),
            "cross_platform": cross,
            "heat_label": heat,
            "heat_class": heat_class,
            "youtube_title": title,
            "thumbnail": thumbnail,
            "hook_line": hook,
            "hashtags": f"#football #soccer #{tag} #footballshorts #trending #fyp",
            "video_length": "45-60 seconds",
            "format": "Face cam + text overlay" if score > 50 else "Text + stock football footage",
            "urls": t.get("urls", [])[:2],
        })

    return ideas
