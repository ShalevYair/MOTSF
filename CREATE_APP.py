"""
יוצר Lightning App ב-Salesforce — "מנהלת תחום יבוא".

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


def create_app(mdapi):
    print("\n" + "="*60)
    print("⚡  יצירת Lightning App")
    print("="*60)
    try:
        app = mdapi.CustomApplication(
            fullName="MOTSF_Import_Manager",
            label="מנהלת תחום יבוא",
            description="מסך ראשי למנהלת תחום יבוא",
            formFactors=["Large"],
            isNavAutoTempTabsDisabled=False,
            isNavPersonalizationDisabled=False,
            navType=mdapi.NavType("Standard"),
            uiType=mdapi.UiType("Lightning"),
            appPreferences=mdapi.AppPreferences(
                enableCustomizeMyTabs=True,
                enableKeyboardShortcuts=True,
                enableListViewHover=True,
                enableListViewReskin=True,
                enablePathAssistant=True,
                progressIndicatorType=mdapi.ProgressIndicatorType("DefaultWizard"),
            ),
            tabs=["standard-home", "Request__c", "Permit__c", "Importer__c"],
        )
        mdapi.CustomApplication.create(app)
        print("  ✅ App נוצר בהצלחה!")
        print(f"\n  🔗  חפש 'מנהלת תחום יבוא' ב-App Launcher")
    except Exception as e:
        err = str(e)
        if any(m.lower() in err.lower() for m in ("already exists", "duplicate")):
            print("  ✅ App כבר קיים")
        else:
            print(f"  ❌ נכשל: {err}")
            return False
    return True


def run(instance_url, access_token):
    sf = Salesforce(instance_url=instance_url, session_id=access_token)
    create_app(sf.mdapi)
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
