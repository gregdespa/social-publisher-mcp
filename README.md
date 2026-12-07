# social-publisher-mcp

Serveur MCP local : un seul appel `publish_reel` publie ta vidéo verticale en Reel Instagram, en Short YouTube et sur TikTok. Uniquement les API officielles, sans abonnement. Tes tokens restent sur ta machine, dans `~/.config/social-publisher/`.

## Installation

```bash
cd social-publisher-mcp
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
claude mcp add social-publisher -s user -- "$PWD/.venv/bin/python" "$PWD/server.py"
```

Ensuite, dans Claude Code : *« publie ~/Videos/reel.mp4 partout avec la légende … »*. Claude te demande de valider l'appel de l'outil : c'est ton « un clic ».

## Ce que chaque plateforme permet gratuitement

| | Sans audit | Pour publier en public directement |
|---|---|---|
| **Instagram** | ✅ Publication publique (ton compte en tant que testeur de ta propre app) | Rien à faire de plus |
| **YouTube** | ⚠️ La vidéo est mise en ligne mais **verrouillée en privé** | Audit gratuit via le *YouTube API Services Audit Form*. Sinon tu la passes en public toi-même dans YouTube Studio |
| **TikTok** | ✅ Mode `draft` : la vidéo arrive dans ta boîte TikTok, tu touches « Publier » dans l'app. ⚠️ En mode `direct`, la publication est forcée en privé | Audit TikTok de l'app (Content Posting API) |

## Configuration (une seule fois par plateforme)

### Instagram (~10 min)
1. Ton compte Instagram doit être **Pro** (Créateur ou Entreprise). C'est gratuit, dans les réglages de l'app.
2. Sur developers.facebook.com : *Create app* → cas d'usage **Instagram** → *API setup with Instagram login*.
3. Ajoute ton compte en tant que **Instagram Tester** (Rôles de l'app), puis accepte l'invitation dans Instagram → Réglages → Apps et sites web.
4. *Generate access tokens* → `python auth.py instagram` → colle le token. Il est rafraîchi automatiquement (validité de 60 jours, renouvelé tous les 30).

### YouTube (~10 min)
1. Sur console.cloud.google.com : nouveau projet → active **YouTube Data API v3**.
2. Écran de consentement OAuth : type *External*, puis **passe-le en « In production »**. En mode *Testing*, le token expire au bout de 7 jours. Google affiche un avertissement « app non vérifiée » : clique sur Continuer, c'est ton app.
3. Identifiants → *OAuth client ID* → type **Desktop app** → télécharge le JSON vers `~/.config/social-publisher/youtube_client_secret.json`.
4. `python auth.py youtube` (le navigateur s'ouvre).
5. Pour la publication publique directe : remplis le *YouTube API Services – Audit and Quota Extension Form*.

### TikTok (~15 min)
1. developers.tiktok.com → *Manage apps* → crée une app, puis ajoute **Login Kit** et **Content Posting API**.
2. Scopes : `user.info.basic`, `video.upload` (et `video.publish` si tu veux le mode direct).
3. Redirect URI : n'importe quelle URL https que tu contrôles (par ex. une page de ton site Vercel). Le script te demande juste de recoller l'URL de retour.
4. `python auth.py tiktok`.

## Outils exposés
- `publish_reel(video_path, caption, platforms_to_post, youtube_title, tags, ai_generated, tiktok_mode)`
- `check_accounts()` : indique les plateformes configurées, sans rien publier.

`ai_generated=True` par défaut : la vidéo est étiquetée comme contenu IA sur YouTube et TikTok, comme le demandent les deux plateformes.
