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

    # --- AppDefinition (מסונן לפי פרופיל) ---
    r = requests.get(f"{api}/query",
        params={"q": "SELECT DurableId, DeveloperName, Label FROM AppDefinition ORDER BY Label"},
        headers=headers, timeout=30)
    apps = r.json().get("records", [])
    print(f"\n📱  AppDefinition ({len(apps)} אפליקציות):")
    for a in apps:
        mark = "⭐" if "import" in a.get("DeveloperName","").lower() or "import" in a.get("Label","").lower() else "  "
        print(f"  {mark}  {a.get('DeveloperName',''):40}  {a.get('Label','')}")

    # --- AppMenuItem (ללא סינון פרופיל) ---
    r2 = requests.get(f"{api}/query",
        params={"q": "SELECT ApplicationId, Name, Label, IsVisible, Type FROM AppMenuItem WHERE Type = 'TabSet' ORDER BY Label"},
        headers=headers, timeout=30)
    items = r2.json().get("records", [])
    print(f"\n📋  AppMenuItem / TabSet ({len(items)} סה\"כ):")
    for a in items:
        mark = "⭐" if "import" in a.get("Name","").lower() or "import" in a.get("Label","").lower() else "  "
        print(f"  {mark}  Name={a.get('Name',''):40}  Label={a.get('Label',''):30}  Visible={a.get('IsVisible','')}")

    sys.exit(0)
