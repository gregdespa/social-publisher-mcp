"""Upload logic for Instagram Reels, YouTube Shorts and TikTok, using only the official APIs."""
import time
from pathlib import Path

import httpx

from common import CONFIG_DIR, load, save

TIMEOUT = httpx.Timeout(60.0, read=600.0, write=600.0)


# ---------------------------------------------------------------- Instagram
# "Instagram API with Instagram Login" (no Facebook Page needed).
# Works in development mode for your own account (added as Instagram tester), no app review.

IG_GRAPH = "https://graph.instagram.com"
IG_VERSION = "v25.0"


def _ig_creds() -> dict:
    c = load("instagram")
    if not c.get("access_token"):
        raise RuntimeError("Instagram non configuré : lance `python auth.py instagram`.")
    # Long-lived tokens last 60 days; refresh once they are > 30 days old.
    if time.time() - c.get("refreshed_at", 0) > 30 * 86400:
        r = httpx.get(f"{IG_GRAPH}/refresh_access_token",
                      params={"grant_type": "ig_refresh_token", "access_token": c["access_token"]})
        if r.status_code == 200:
            c["access_token"] = r.json()["access_token"]
            c["refreshed_at"] = time.time()
            save("instagram", c)
    return c


def publish_instagram(video: Path, caption: str, share_to_feed: bool = True) -> dict:
    c = _ig_creds()
    tok, uid = c["access_token"], c["user_id"]
    size = video.stat().st_size

    # 1. Create a resumable Reels container
    r = httpx.post(f"{IG_GRAPH}/{IG_VERSION}/{uid}/media", data={
        "media_type": "REELS", "upload_type": "resumable", "caption": caption,
        "share_to_feed": str(share_to_feed).lower(), "access_token": tok,
    }, timeout=TIMEOUT)
    r.raise_for_status()
    container = r.json()
    cid = container["id"]
    upload_uri = container.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{IG_VERSION}/{cid}"

    # 2. Send the local file bytes
    with open(video, "rb") as f:
        r = httpx.post(upload_uri, headers={
            "Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(size),
        }, content=f.read(), timeout=TIMEOUT)
    r.raise_for_status()

    # 3. Wait for Instagram to process the video
    for _ in range(120):
        s = httpx.get(f"{IG_GRAPH}/{IG_VERSION}/{cid}",
                      params={"fields": "status_code,status", "access_token": tok}).json()
        if s.get("status_code") == "FINISHED":
            break
        if s.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram a refusé la vidéo : {s}")
        time.sleep(5)
    else:
        raise RuntimeError("Instagram : traitement trop long (10 min), réessaie plus tard.")

    # 4. Publish
    r = httpx.post(f"{IG_GRAPH}/{IG_VERSION}/{uid}/media_publish",
                   data={"creation_id": cid, "access_token": tok}, timeout=TIMEOUT)
    r.raise_for_status()
    media_id = r.json()["id"]
    link = httpx.get(f"{IG_GRAPH}/{IG_VERSION}/{media_id}",
                     params={"fields": "permalink", "access_token": tok}).json().get("permalink")
    return {"platform": "instagram", "status": "published", "media_id": media_id, "url": link}


# ---------------------------------------------------------------- YouTube
# YouTube Data API v3. Free (100 uploads/day), BUT videos from an API project that has not
# passed YouTube's compliance audit are locked to private. See README.

YT_SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def _yt_service():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    tok_file = CONFIG_DIR / "youtube_token.json"
    if not tok_file.exists():
        raise RuntimeError("YouTube non configuré : lance `python auth.py youtube`.")
    creds = Credentials.from_authorized_user_file(str(tok_file), YT_SCOPES)
    if not creds.valid and creds.refresh_token:
        creds.refresh(Request())
        tok_file.write_text(creds.to_json())
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def publish_youtube(video: Path, title: str, description: str, tags: list[str] | None,
                    privacy: str = "public", ai_generated: bool = False) -> dict:
    from googleapiclient.http import MediaFileUpload

    yt = _yt_service()
    if "#shorts" not in (title + description).lower():
        description = (description + "\n\n#Shorts").strip()
    body = {
        "snippet": {"title": title[:100], "description": description[:5000],
                    "tags": tags or [], "categoryId": "22"},
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False,
                   "containsSyntheticMedia": ai_generated},
    }
    media = MediaFileUpload(str(video), chunksize=8 * 1024 * 1024, resumable=True)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    vid = resp["id"]
    actual = resp.get("status", {}).get("privacyStatus")
    out = {"platform": "youtube", "status": "uploaded", "video_id": vid,
           "url": f"https://youtube.com/shorts/{vid}", "privacy": actual}
    if privacy == "public" and actual != "public":
        out["warning"] = ("YouTube a forcé la vidéo en privé : ton projet Google Cloud n'a pas "
                          "passé l'audit YouTube API. Passe-la en public dans YouTube Studio, "
                          "ou demande l'audit (gratuit) — voir README.")
    return out


# ---------------------------------------------------------------- TikTok
# Content Posting API. Two modes:
#  - "draft"  : video lands in your TikTok inbox, you tap "Publier" in the app (works without audit).
#  - "direct" : posts straight to the profile, but forced to SELF_ONLY until TikTok audits your app.

TT_API = "https://open.tiktokapis.com/v2"


def _tt_token() -> str:
    c = load("tiktok")
    if not c.get("refresh_token"):
        raise RuntimeError("TikTok non configuré : lance `python auth.py tiktok`.")
    if time.time() > c.get("expires_at", 0) - 300:
        r = httpx.post(f"{TT_API}/oauth/token/", data={
            "client_key": c["client_key"], "client_secret": c["client_secret"],
            "grant_type": "refresh_token", "refresh_token": c["refresh_token"],
        })
        r.raise_for_status()
        j = r.json()
        if "access_token" not in j:
            raise RuntimeError(f"TikTok : rafraîchissement du token refusé ({j}). Relance `python auth.py tiktok`.")
        c.update(access_token=j["access_token"], refresh_token=j.get("refresh_token", c["refresh_token"]),
                 expires_at=time.time() + j["expires_in"])
        save("tiktok", c)
    return c["access_token"]


def _tt_chunks(size: int) -> tuple[int, int]:
    MB = 1024 * 1024
    if size <= 64 * MB:
        return size, 1
    chunk = 10 * MB
    return chunk, size // chunk  # last chunk absorbs the remainder (TikTok rule)


def publish_tiktok(video: Path, caption: str, mode: str = "draft",
                   privacy: str = "SELF_ONLY", ai_generated: bool = False) -> dict:
    tok = _tt_token()
    h = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8"}
    size = video.stat().st_size
    chunk, count = _tt_chunks(size)
    source = {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk, "total_chunk_count": count}

    if mode == "direct":
        body = {"post_info": {"title": caption[:2200], "privacy_level": privacy,
                              "is_aigc": ai_generated, "disable_comment": False,
                              "disable_duet": False, "disable_stitch": False},
                "source_info": source}
        url = f"{TT_API}/post/publish/video/init/"
    else:
        body = {"source_info": source}
        url = f"{TT_API}/post/publish/inbox/video/init/"

    r = httpx.post(url, headers=h, json=body, timeout=TIMEOUT)
    j = r.json()
    if j.get("error", {}).get("code") not in (None, "ok"):
        raise RuntimeError(f"TikTok : {j['error']}")
    publish_id, upload_url = j["data"]["publish_id"], j["data"]["upload_url"]

    with open(video, "rb") as f:
        for i in range(count):
            start = i * chunk
            end = size - 1 if i == count - 1 else start + chunk - 1
            f.seek(start)
            data = f.read(end - start + 1)
            r = httpx.put(upload_url, content=data, timeout=TIMEOUT, headers={
                "Content-Type": "video/mp4", "Content-Length": str(len(data)),
                "Content-Range": f"bytes {start}-{end}/{size}"})
            if r.status_code not in (200, 201, 206):
                raise RuntimeError(f"TikTok upload chunk {i}: HTTP {r.status_code} {r.text[:200]}")

    status = "unknown"
    for _ in range(60):
        s = httpx.post(f"{TT_API}/post/publish/status/fetch/", headers=h,
                       json={"publish_id": publish_id}).json()
        status = s.get("data", {}).get("status", status)
        if status in ("SEND_TO_USER_INBOX", "PUBLISH_COMPLETE", "FAILED"):
            break
        time.sleep(5)
    if status == "FAILED":
        raise RuntimeError(f"TikTok a refusé la vidéo : {s}")
    out = {"platform": "tiktok", "mode": mode, "status": status, "publish_id": publish_id}
    if mode == "draft":
        out["next_step"] = "Ouvre TikTok : notification dans ta boîte de réception → finalise et publie."
    return out
