import jwt, time, requests, sys
from pathlib import Path

FOLDER = Path(__file__).parent
KEY_FILE = FOLDER / "server.key"
CONFIG_FILE = FOLDER / "Agentic.txt"

# --- קריאת הקונפיג ---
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
    elif low.startswith("consumer secret"):
        cfg["consumer_secret"] = lines[i + 1]

for req in ("base_url", "username", "consumer_key"):
    if not cfg.get(req):
        sys.exit(f"❌ לא נמצא בקובץ: {req}")

private_key = KEY_FILE.read_text()
print(f"➡️  Username: {cfg['username']}")
print(f"➡️  My Domain: {cfg['base_url']}")


def try_login(aud):
    payload = {
        "iss": cfg["consumer_key"],
        "sub": cfg["username"],
        "aud": aud,
        "exp": int(time.time()) + 300,
    }
    assertion = jwt.encode(payload, private_key, algorithm="RS256")
    return requests.post(
        f"{cfg['base_url']}/services/oauth2/token",
        data={
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "assertion": assertion,
        },
        timeout=30,
    )


for aud in ("https://test.salesforce.com", cfg["base_url"]):
    print(f"\n🔑 מנסה אימות (aud={aud}) ...")
    resp = try_login(aud)
    data = resp.json()

    if resp.status_code == 200:
        print("✅ התחברת בהצלחה!")
        print("   instance_url:", data.get("instance_url"))

        # --- הצגת כל הישויות (objects) ---
        headers = {"Authorization": f"Bearer {data['access_token']}"}
        q = requests.get(
            f"{data['instance_url']}/services/data/v60.0/sobjects",
            headers=headers,
            timeout=30,
        )
        objs = q.json().get("sobjects", [])
        custom = [o for o in objs if o["name"].endswith("__c")]

        print(f"\n📊 נמצאו {len(objs)} ישויות סה\"כ ({len(custom)} מותאמות אישית):\n")
        for o in sorted(objs, key=lambda x: x["name"]):
            mark = "🔧" if o["name"].endswith("__c") else "  "
            print(f"{mark} {o['name']:45} | {o['label']}")

        # רוצה רק את המותאמות אישית? בטל את ההערה מהשורות הבאות:
        # print("\n--- רק Custom Objects ---")
        # for o in sorted(custom, key=lambda x: x["name"]):
        #     print(f"🔧 {o['name']:45} | {o['label']}")

        sys.exit(0)

    err = data.get("error", "")
    print(f"❌ נכשל [{resp.status_code}]: {err} - {data.get('error_description')}")
    if err != "invalid_grant" or "audience" not in str(data.get("error_description", "")).lower():
        break

sys.exit(1)
