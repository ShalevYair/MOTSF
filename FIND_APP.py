"""שולף את כל ה-Lightning Apps הקיימים כדי לאתר את שמנו."""

import jwt, time, requests, sys
from pathlib import Path

FOLDER = Path(__file__).parent
KEY_FILE = FOLDER / "server.key"
CONFIG_FILE = FOLDER / "Agentic.txt"

lines = [l.strip() for l in CONFIG_FILE.read_text(encoding="utf-8").splitlines() if l.strip()]
cfg = {}
for i, l in enumerate(lines):
    low = l.lower()
    if low.startswith("base url"):
        cfg["base_url"] = l.split(":", 1)[1].strip().rstrip("/")
    elif "@" in l and "url" not in low:
        cfg["username"] = l
    elif low.startswith("consumer key"):
        cfg["consumer_key"] = lines[i + 1]

private_key = KEY_FILE.read_text()

for aud in ("https://test.salesforce.com", cfg["base_url"]):
    payload = {"iss": cfg["consumer_key"], "sub": cfg["username"], "aud": aud, "exp": int(time.time()) + 300}
    assertion = jwt.encode(payload, private_key, algorithm="RS256")
    resp = requests.post(f"{cfg['base_url']}/services/oauth2/token",
        data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion}, timeout=30)
    data = resp.json()
    if resp.status_code != 200:
        continue

    headers = {"Authorization": f"Bearer {data['access_token']}"}
    api = f"{data['instance_url']}/services/data/v60.0"

    r = requests.get(f"{api}/query",
        params={"q": "SELECT DurableId, DeveloperName, Label, Description FROM AppDefinition ORDER BY Label"},
        headers=headers, timeout=30)

    apps = r.json().get("records", [])
    print(f"\n📱  נמצאו {len(apps)} אפליקציות:\n")
    for a in apps:
        label = a.get("Label", "")
        dev = a.get("DeveloperName", "")
        mark = "⭐" if "motsf" in dev.lower() or "import" in dev.lower() or "מנהלת" in label else "  "
        print(f"  {mark}  DeveloperName={dev!r:40}  Label={label!r}")

    sys.exit(0)
