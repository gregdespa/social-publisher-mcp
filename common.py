"""Shared helpers: config folder, token storage."""
import json
import os
from pathlib import Path

CONFIG_DIR = Path(os.environ.get("SOCIAL_PUBLISHER_HOME", Path.home() / ".config" / "social-publisher"))
CONFIG_DIR.mkdir(parents=True, exist_ok=True)
try:
    os.chmod(CONFIG_DIR, 0o700)
except OSError:
    pass


def load(name: str) -> dict:
    p = CONFIG_DIR / f"{name}.json"
    return json.loads(p.read_text()) if p.exists() else {}


def save(name: str, data: dict) -> None:
    p = CONFIG_DIR / f"{name}.json"
    p.write_text(json.dumps(data, indent=2))
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass
