"""One-time account setup. Usage: python auth.py instagram|youtube|tiktok"""
import secrets
import sys
import time
import urllib.parse
import webbrowser

import httpx

from common import CONFIG_DIR, save


def instagram():
    print("Meta dashboard → ton app → Instagram → 'API setup with Instagram login'\n"
          "→ 'Generate access tokens' → ajoute ton compte → copie le token.")
    tok = input("Colle le token Instagram : ").strip()
    me = httpx.get("https://graph.instagram.com/me",
                   params={"fields": "user_id,username", "access_token": tok}).json()
    if "user_id" not in me:
        sys.exit(f"Token refusé : {me}")
    save("instagram", {"access_token": tok, "user_id": me["user_id"],
                       "username": me.get("username"), "refreshed_at": time.time()})
    print(f"OK, Instagram connecté : @{me.get('username')}")


def youtube():
    from google_auth_oauthlib.flow import InstalledAppFlow
    secret = CONFIG_DIR / "youtube_client_secret.json"
    if not secret.exists():
        sys.exit(f"Place le JSON OAuth (type 'Desktop app') de Google Cloud ici : {secret}")
    flow = InstalledAppFlow.from_client_secrets_file(
        str(secret), ["https://www.googleapis.com/auth/youtube.upload"])
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    (CONFIG_DIR / "youtube_token.json").write_text(creds.to_json())
    print("OK, YouTube connecté.")


def tiktok():
    key = input("TikTok client_key : ").strip()
    sec = input("TikTok client_secret : ").strip()
    redirect = input("Redirect URI enregistré dans l'app TikTok : ").strip()
    state = secrets.token_urlsafe(16)
    url = "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode({
        "client_key": key, "scope": "user.info.basic,video.upload,video.publish",
        "response_type": "code", "redirect_uri": redirect, "state": state})
    print(f"\nOuvre ce lien et autorise l'app :\n{url}\n")
    webbrowser.open(url)
    back = input("Colle l'URL complète de la page où TikTok t'a renvoyé (même si elle affiche une erreur) : ")
    q = urllib.parse.parse_qs(urllib.parse.urlparse(back.strip()).query)
    if q.get("state", [""])[0] != state:
        sys.exit("State invalide, recommence.")
    r = httpx.post("https://open.tiktokapis.com/v2/oauth/token/", data={
        "client_key": key, "client_secret": sec, "code": q["code"][0],
        "grant_type": "authorization_code", "redirect_uri": redirect}).json()
    if "access_token" not in r:
        sys.exit(f"Échec : {r}")
    save("tiktok", {"client_key": key, "client_secret": sec, "access_token": r["access_token"],
                    "refresh_token": r["refresh_token"], "expires_at": time.time() + r["expires_in"]})
    print("OK, TikTok connecté.")


if __name__ == "__main__":
    {"instagram": instagram, "youtube": youtube, "tiktok": tiktok}[sys.argv[1]]()
