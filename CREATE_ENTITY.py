import jwt, time, requests, sys
from pathlib import Path
from simple_salesforce import Salesforce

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


def create_object_and_field(instance_url, access_token):
    sf = Salesforce(instance_url=instance_url, session_id=access_token)
    mdapi = sf.mdapi

    # --- יצירת Custom Object ---
    print("\n🏗️  יוצר Custom Object: TestObject__c ...")
    try:
        obj = mdapi.CustomObject(
            fullName="TestObject__c",
            label="Test Object",
            pluralLabel="Test Objects",
            nameField=mdapi.CustomField(
                label="Name",
                type=mdapi.FieldType("Text")
            ),
            deploymentStatus=mdapi.DeploymentStatus("Deployed"),
            sharingModel=mdapi.SharingModel("ReadWrite")
        )
        mdapi.CustomObject.create(obj)
        print("✅ Object נוצר בהצלחה!")
    except Exception as e:
        print(f"❌ Object נכשל: {e}")
        return

    # --- יצירת Text Field ---
    print("\n🔤 יוצר Text Field: TestField__c ...")
    try:
        field = mdapi.CustomField(
            fullName="TestObject__c.TestField__c",
            label="Test Field",
            type=mdapi.FieldType("Text"),
            length=255
        )
        mdapi.CustomField.create(field)
        print("✅ Field נוצר בהצלחה!")
    except Exception as e:
        print(f"❌ Field נכשל: {e}")


# --- אימות ---
for aud in ("https://test.salesforce.com", cfg["base_url"]):
    print(f"\n🔑 מנסה אימות (aud={aud}) ...")
    resp = try_login(aud)
    data = resp.json()

    if resp.status_code == 200:
        print("✅ התחברת בהצלחה!")
        print("   instance_url:", data.get("instance_url"))
        create_object_and_field(data["instance_url"], data["access_token"])
        sys.exit(0)

    err = data.get("error", "")
    print(f"❌ נכשל [{resp.status_code}]: {err} - {data.get('error_description')}")
    if err != "invalid_grant" or "audience" not in str(data.get("error_description", "")).lower():
        break

sys.exit(1)
