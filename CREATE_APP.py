"""
יוצר Custom Tabs ו-Lightning App ב-Salesforce — "מנהלת תחום יבוא".

האפליקציה תופיע ב-App Launcher ותכלול טאבים:
בית, בקשות, רישיונות, יבואנים.
"""

import jwt, time, requests, sys
from pathlib import Path
from simple_salesforce import Salesforce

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

for req in ("base_url", "username", "consumer_key"):
    if not cfg.get(req):
        sys.exit(f"❌ לא נמצא בקובץ: {req}")

private_key = KEY_FILE.read_text()

TABS = [
    ("Request__c",  "Request__c",  "בקשות"),
    ("Permit__c",   "Permit__c",   "רישיונות"),
    ("Importer__c", "Importer__c", "יבואנים"),
]


def create_tabs(mdapi):
    print("\n" + "="*60)
    print("🗂️   יצירת Custom Tabs")
    print("="*60)
    tab_names = []
    for full_name, obj, label in TABS:
        try:
            tab = mdapi.CustomTab(
                fullName=full_name,
                label=label,
                customObject=True,
                motif="Custom62: Handsaw",
            )
            mdapi.CustomTab.create(tab)
            print(f"  ✅ נוצר: {full_name}")
        except Exception as e:
            err = str(e)
            if any(m.lower() in err.lower() for m in ("already exists", "duplicate")):
                print(f"  ⏭  קיים:  {full_name}")
            else:
                print(f"  ❌ נכשל: {full_name} — {err}")
        tab_names.append(full_name)
    return tab_names


def create_app(mdapi, tab_names):
    print("\n" + "="*60)
    print("⚡  יצירת Lightning App")
    print("="*60)
    try:
        # מחיקת גרסה קיימת אם יש (Classic שנוצרה בטעות)
        try:
            mdapi.CustomApplication.delete("MOTSF_Import_Manager")
            print("  🗑️   מחק גרסה קיימת (Classic)")
        except Exception:
            pass

        app = mdapi.CustomApplication(
            fullName="MOTSF_Import_Manager",
            label="מנהלת תחום יבוא",
            uiType=mdapi.UiType("Lightning"),
            navType=mdapi.NavType("Standard"),
            formFactors=["Large"],
            tabs=["standard-home"] + tab_names,
        )
        mdapi.CustomApplication.create(app)
        print("  ✅ App נוצר בהצלחה!")
        print("  🔗  חפש 'מנהלת תחום יבוא' ב-App Launcher")
    except Exception as e:
        err = str(e)
        if any(m.lower() in err.lower() for m in ("already exists", "duplicate")):
            print("  ✅ App כבר קיים")
        else:
            print(f"  ❌ נכשל: {err}")


def run(instance_url, access_token):
    sf = Salesforce(instance_url=instance_url, session_id=access_token)
    tab_names = create_tabs(sf.mdapi)
    create_app(sf.mdapi, tab_names)
    print("\n✅ סיום!")


for aud in ("https://test.salesforce.com", cfg["base_url"]):
    print(f"\n🔑 מנסה אימות (aud={aud}) ...")
    payload = {
        "iss": cfg["consumer_key"],
        "sub": cfg["username"],
        "aud": aud,
        "exp": int(time.time()) + 300,
    }
    assertion = jwt.encode(payload, private_key, algorithm="RS256")
    resp = requests.post(
        f"{cfg['base_url']}/services/oauth2/token",
        data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion},
        timeout=30,
    )
    data = resp.json()

    if resp.status_code == 200:
        print("✅ התחברת בהצלחה!")
        run(data["instance_url"], data["access_token"])
        sys.exit(0)

    err = data.get("error", "")
    print(f"❌ נכשל [{resp.status_code}]: {err} - {data.get('error_description')}")
    if err != "invalid_grant" or "audience" not in str(data.get("error_description", "")).lower():
        break

sys.exit(1)
