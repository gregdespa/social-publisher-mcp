"""MCP server: publish one vertical video to Instagram Reels, YouTube Shorts and TikTok."""
from pathlib import Path
from typing import Literal

try:  # mcp >= 2
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server

import platforms

mcp = _Server("social-publisher")

Platform = Literal["instagram", "youtube", "tiktok"]


def _video(path: str) -> Path:
    p = Path(path).expanduser().resolve()
    if not p.is_file():
        raise FileNotFoundError(f"Vidéo introuvable : {p}")
    return p


@mcp.tool()
def publish_reel(
    video_path: str,
    caption: str,
    platforms_to_post: list[Platform] = ["instagram", "youtube", "tiktok"],
    youtube_title: str | None = None,
    tags: list[str] | None = None,
    ai_generated: bool = True,
    tiktok_mode: Literal["draft", "direct"] = "draft",
) -> list[dict]:
    """Publish a local vertical video (MP4, 9:16, < 3 min) as an Instagram Reel, a YouTube Short
    and a TikTok in one go. Always show the user the caption and target platforms and get an
    explicit yes before calling this: it posts publicly.

    caption: text used on Instagram/TikTok and as the YouTube description.
    youtube_title: defaults to the first line of the caption (max 100 chars).
    ai_generated: labels the video as AI-made on YouTube and TikTok (required for AI content).
    tiktok_mode: "draft" sends it to the TikTok inbox to finish in the app; "direct" posts it
      (private-only until the user's TikTok app passes audit).
    Each platform is attempted independently; failures are reported, not fatal.
    """
    video = _video(video_path)
    first_line = caption.strip().splitlines()[0][:100] if caption.strip() else video.stem
    title = youtube_title or first_line
    results = []
    for p in platforms_to_post:
        try:
            if p == "instagram":
                results.append(platforms.publish_instagram(video, caption))
            elif p == "youtube":
                results.append(platforms.publish_youtube(video, title, caption, tags,
                                                         ai_generated=ai_generated))
            elif p == "tiktok":
                results.append(platforms.publish_tiktok(video, caption, mode=tiktok_mode,
                                                        ai_generated=ai_generated))
        except Exception as e:  # keep going on the other platforms
            results.append({"platform": p, "status": "error", "error": str(e)})
    return results


@mcp.tool()
def check_accounts() -> dict:
    """Show which platforms are configured (tokens present) without posting anything."""
    from common import CONFIG_DIR, load
    return {
        "instagram": bool(load("instagram").get("access_token")),
        "youtube": (CONFIG_DIR / "youtube_token.json").exists(),
        "tiktok": bool(load("tiktok").get("refresh_token")),
        "config_dir": str(CONFIG_DIR),
    }


if __name__ == "__main__":
    mcp.run()
