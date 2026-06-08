"""
CREATE_TABS.py
--------------
יוצר Custom Tabs לכל ישויות MOTSF ומעדכן את Lightning App לכלול אותם.

מה הסקריפט עושה:
  1. יוצר CustomTab לכל ישות ראשית (עם אייקון סטנדרטי)
  2. מעדכן את Lightning App MOTSF_Import_Manager לכלול את הטאבים
  3. מדפיס אישור של הטאבים שנוצרו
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
        sys.exit(f"❌ לא נמצא: {req}")

private_key = KEY_FILE.read_text()
print(f"➡️  Username: {cfg['username']}")

# ישויות ראשיות שצריכות טאב (לא כולל לוגים וסיווגים שהם sub-objects)
TABS = [
    ("Importer__c",    "יבואנים",          "custom85"),
    ("Request__c",     "בקשות",            "custom14"),
    ("Permit__c",      "רישיונות",         "custom13"),
    ("Document__c",    "מסמכים",           "custom53"),
    ("RequestAgent__c","סוכנים בבקשות",    "custom21"),
    ("PermitAgent__c", "סוכנים ברישיונות", "custom22"),
]

APP_FULL_NAME = "MOTSF_Import_Manager"
APP_LABEL     = "מנהלת תחום יבוא"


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
        data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion},
        timeout=30,
    )


def run(instance_url, access_token):
    sf = Salesforce(instance_url=instance_url, session_id=access_token)
    mdapi = sf.mdapi

    # -----------------------------------------------------------------------
    # 1. יצירת Custom Tabs
    # -----------------------------------------------------------------------
    print("\n" + "="*60)
    print("📑  יצירת Custom Tabs")
    print("="*60)

    created_tabs = []
    for obj, label, motif in TABS:
        tab_name = obj  # fullName של CustomTab = שם האובייקט
        try:
            tab = mdapi.CustomTab(
                fullName=tab_name,
                label=label,
                customObject=True,
                motif=f"Custom: {motif}",
            )
            mdapi.CustomTab.create(tab)
            print(f"  ✅ {obj} — '{label}'")
            created_tabs.append(tab_name)
        except Exception as e:
            err = str(e)
            if any(m in err.lower() for m in ("already exists", "duplicate", "duplicate_value")):
                print(f"  ℹ️  {obj} — כבר קיים")
                created_tabs.append(tab_name)
            else:
                print(f"  ❌ {obj}: {err}")

    # -----------------------------------------------------------------------
    # 2. עדכון Lightning App לכלול את הטאבים
    # -----------------------------------------------------------------------
    print("\n" + "="*60)
    print("⚡  עדכון Lightning App")
    print("="*60)

    tab_refs = ["standard-home"] + created_tabs

    try:
        app = mdapi.CustomApplication(
            fullName=APP_FULL_NAME,
            label=APP_LABEL,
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
            tabs=tab_refs,
        )
        mdapi.CustomApplication.update(app)
        print(f"  ✅ App עודכן עם {len(tab_refs)} טאבים")
        for t in tab_refs:
            print(f"     • {t}")
    except Exception as e:
        print(f"  ❌ עדכון App נכשל: {e}")

    # -----------------------------------------------------------------------
    # 3. הוספת נראות טאבים לפרופיל Admin
    # -----------------------------------------------------------------------
    print("\n" + "="*60)
    print("👤  עדכון נראות טאבים לפרופיל Admin")
    print("="*60)

    admin_tabs = []
    for obj, _, _ in TABS:
        admin_tabs.append(mdapi.ProfileTabVisibility(
            tab=obj,
            visibility=mdapi.TabVisibility("DefaultOn"),
        ))

    try:
        profile_meta = mdapi.Profile(
            fullName="Admin",
            tabVisibilities=admin_tabs,
        )
        mdapi.Profile.update(profile_meta)
        print("  ✅ Profile Admin עודכן — כל הטאבים פעילים")
    except Exception as e:
        print(f"  ⚠️  עדכון Profile נכשל: {e}")
        print("     פתח ידנית: Setup → Profiles → System Administrator → Object Settings")

    print("\n\n✅ סיום!")
    print("   רענן את הדפדפן ב-Salesforce ועבור לאפליקציה 'מנהלת תחום יבוא'")
    print("   אם לא רואה את האפליקציה — לחץ על App Launcher (9 נקודות) וחפש אותה")


for aud in ("https://test.salesforce.com", cfg["base_url"]):
    print(f"\n🔑 מנסה אימות (aud={aud}) ...")
    resp = try_login(aud)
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
