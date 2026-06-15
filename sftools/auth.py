"""
sftools.auth — אימות JWT Bearer Flow מול Salesforce.

מצפה לשני קבצים בתיקיית הפרויקט (או בתיקיית האב):
  server.key  — המפתח הפרטי
  Agentic.txt — Base URL, Username, Consumer Key
"""

import time
from pathlib import Path

import jwt
import requests


def load_config(folder=None):
    """טוען את server.key ו-Agentic.txt. מחפש בתיקייה הנתונה ואז בהורה."""
    folder = Path(folder) if folder else Path.cwd()
    if not (folder / "Agentic.txt").exists() and (folder.parent / "Agentic.txt").exists():
        folder = folder.parent

    config_file = folder / "Agentic.txt"
    key_file = folder / "server.key"
    if not config_file.exists():
        raise FileNotFoundError(f"Agentic.txt לא נמצא ב-{folder}")
    if not key_file.exists():
        raise FileNotFoundError(f"server.key לא נמצא ב-{folder}")

    raw = config_file.read_text(encoding="utf-8").splitlines()
    lines = [ln.strip() for ln in raw if ln.strip()]
    cfg = {}
    for i, ln in enumerate(lines):
        low = ln.lower()
        if low.startswith("base url"):
            cfg["base_url"] = ln.split(":", 1)[1].strip().rstrip("/")
        elif "@" in ln and "url" not in low:
            cfg["username"] = ln
        elif low.startswith("consumer key"):
            cfg["consumer_key"] = lines[i + 1]

    for req in ("base_url", "username", "consumer_key"):
        if not cfg.get(req):
            raise ValueError(f"חסר ב-Agentic.txt: {req}")

    cfg["private_key"] = key_file.read_text()
    return cfg


def jwt_login(cfg, verbose=True):
    """מתחבר ב-JWT. מנסה aud של sandbox ואז את ה-Base URL.
    מחזיר (instance_url, access_token)."""
    last_error = None
    for aud in ("https://test.salesforce.com", "https://login.salesforce.com", cfg["base_url"]):
        if verbose:
            print(f"🔑 מנסה אימות (aud={aud}) ...")
        payload = {
            "iss": cfg["consumer_key"], "sub": cfg["username"],
            "aud": aud, "exp": int(time.time()) + 300,
        }
        assertion = jwt.encode(payload, cfg["private_key"], algorithm="RS256")
        resp = requests.post(
            f"{cfg['base_url']}/services/oauth2/token",
            data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                  "assertion": assertion},
            timeout=30,
        )
        data = resp.json()
        if resp.status_code == 200:
            if verbose:
                print("✅ התחברת בהצלחה!")
            return data["instance_url"], data["access_token"]
        last_error = f"[{resp.status_code}] {data.get('error')} - {data.get('error_description')}"
        err = data.get("error", "")
        desc = str(data.get("error_description", "")).lower()
        if err != "invalid_grant" or "audience" not in desc:
            break
    raise ConnectionError(f"אימות נכשל: {last_error}")
