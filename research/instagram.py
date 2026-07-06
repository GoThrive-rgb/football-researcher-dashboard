import re

SKIP_TAGS = {
    "#football", "#soccer", "#sport", "#sports", "#love",
    "#follow", "#like", "#instagood", "#photo", "#instagram",
    "#a", "#the", "#fyp",
}

HASHTAGS = ["football", "soccer", "premierleague", "championsleague", "footballshorts"]


def fetch(username: str = "", password: str = ""):
    if not username or not password:
        return [{
            "topic": "Instagram: Add INSTAGRAM_USERNAME and INSTAGRAM_PASSWORD to .env",
            "source": "Instagram", "score": 0,
            "url": "https://www.instagram.com",
        }]

    try:
        import instaloader
    except ImportError:
        return [{
            "topic": "Instagram: Run 'pip install instaloader' to enable",
            "source": "Instagram", "score": 0, "url": "",
        }]

    try:
        L = instaloader.Instaloader(quiet=True, download_pictures=False,
                                     download_videos=False, download_video_thumbnails=False,
                                     download_geotags=False, download_comments=False,
                                     save_metadata=False)
        L.login(username, password)

        tag_counts: dict[str, int] = {}

        for hashtag_name in HASHTAGS[:2]:  # limit to avoid rate limits
            try:
                tag = instaloader.Hashtag.from_name(L.context, hashtag_name)
                for i, post in enumerate(tag.get_top_posts()):
                    if i >= 15:
                        break
                    caption = post.caption or ""
                    likes = post.likes or 0
                    tags = re.findall(r"#[a-zA-Z]\w*", caption)
                    for t in tags[:6]:
                        tl = t.lower()
                        if tl not in SKIP_TAGS and len(tl) > 4:
                            tag_counts[tl] = tag_counts.get(tl, 0) + max(1, likes // 500)
            except Exception:
                continue

        if not tag_counts:
            return [{"topic": "Instagram: No trending tags found", "source": "Instagram", "score": 0, "url": ""}]

        return [
            {
                "topic": tag.replace("#", "").replace("_", " "),
                "url": f"https://www.instagram.com/explore/tags/{tag.replace('#', '')}/",
                "source": "Instagram",
                "score": score,
            }
            for tag, score in sorted(tag_counts.items(), key=lambda x: -x[1])[:15]
        ]

    except Exception as e:
        return [{"topic": f"Instagram error: {str(e)[:120]}", "source": "Instagram", "score": 0, "url": ""}]
