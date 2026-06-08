"""
FIX_APP_VISIBILITY.py
---------------------
משייך את Lightning App MOTSF_Import_Manager לפרופיל System Administrator
כדי שיופיע ב-App Launcher.

בנוסף — מוודא שה-Permission Set MOTSF_Full משויך למשתמש הנוכחי.
"""

import jwt, time, requests, sys
from pathlib import Path
from urllib.parse import quote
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

APP_FULL_NAME = "MOTSF_Import_Manager"
PERMISSION_SET_NAME = "MOTSF_Full"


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


def soql(api, headers, query):
    r = requests.get(f"{api}/query?q={quote(query)}", headers=headers, timeout=30)
    r.raise_for_status()
    return r.json().get("records", [])


def run(instance_url, access_token):
    sf = Salesforce(instance_url=instance_url, session_id=access_token)
    mdapi = sf.mdapi
    headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
    api = f"{instance_url}/services/data/v60.0"

    # -----------------------------------------------------------------------
    # 1. שליפת שם הפרופיל האמיתי (Admin או System Administrator)
    # -----------------------------------------------------------------------
    print("\n" + "="*60)
    print("👤  שליפת פרופילים")
    print("="*60)
    profiles = soql(api, headers, "SELECT Id, Name FROM Profile ORDER BY Name")
    for p in profiles:
        print(f"  • {p['Name']}")

    # ב-Metadata API הפרופיל System Administrator נקרא תמיד "Admin"
    admin_profile = next((p for p in profiles if p["Name"] in ("Admin", "System Administrator")), None)
    if not admin_profile:
        print("  ⚠️  לא נמצא פרופיל Admin/System Administrator")
        admin_profile_name = "Admin"
    else:
        # REST API מחזיר "System Administrator" אבל Metadata API מצפה ל-"Admin"
        admin_profile_name = "Admin"
    print(f"\n  ✅ משתמשים בפרופיל (Metadata API name): '{admin_profile_name}'")

    # -----------------------------------------------------------------------
    # 2. שיוך App לפרופיל דרך Metadata API
    # -----------------------------------------------------------------------
    print("\n" + "="*60)
    print("⚡  שיוך Lightning App לפרופיל")
    print("="*60)

    # עדכון הפרופיל כך שהאפליקציה תהיה visible ו-default
    try:
        profile_meta = mdapi.Profile(
            fullName=admin_profile_name,
            applicationVisibilities=[
                mdapi.ProfileApplicationVisibility(
                    application=APP_FULL_NAME,
                    default=True,
                    visible=True,
                )
            ],
        )
        mdapi.Profile.update(profile_meta)
        print(f"  ✅ App '{APP_FULL_NAME}' שויך לפרופיל '{admin_profile_name}' (visible + default)")
    except Exception as e:
        print(f"  ❌ שיוך App נכשל: {e}")

    # עדכון ה-App עם navItems (נדרש ב-Lightning Experience)
    try:
        nav_items = [mdapi.AppMenuItem(name="Home", type=mdapi.AppMenuItemType("Standard"))]
        for obj in ["Importer__c", "Request__c", "Permit__c", "Document__c",
                    "RequestAgent__c", "PermitAgent__c"]:
            nav_items.append(mdapi.AppMenuItem(name=obj, type=mdapi.AppMenuItemType("Entity")))

        app = mdapi.CustomApplication(
            fullName=APP_FULL_NAME,
            label=APP_LABEL,
            formFactors=["Large"],
            isNavAutoTempTabsDisabled=False,
            isNavPersonalizationDisabled=False,
            navType=mdapi.NavType("Standard"),
            uiType=mdapi.UiType("Lightning"),
            navItems=nav_items,
            tabs=["standard-home", "Importer__c", "Request__c", "Permit__c",
                  "Document__c", "RequestAgent__c", "PermitAgent__c"],
        )
        mdapi.CustomApplication.update(app)
        print(f"  ✅ App עודכן עם navItems ל-Lightning")
    except Exception as e:
        print(f"  ❌ עדכון navItems נכשל: {e}")

    # -----------------------------------------------------------------------
    # 3. בדיקת שיוך Permission Set למשתמש
    # -----------------------------------------------------------------------
    print("\n" + "="*60)
    print("🔑  בדיקת Permission Set")
    print("="*60)

    users = soql(api, headers, f"SELECT Id, Name FROM User WHERE Username = '{cfg['username']}'")
    if not users:
        print(f"  ⚠️  לא נמצא משתמש")
    else:
        user_id = users[0]["Id"]
        print(f"  משתמש: {users[0]['Name']} ({user_id})")

        ps_records = soql(api, headers, f"SELECT Id FROM PermissionSet WHERE Name = '{PERMISSION_SET_NAME}'")
        if not ps_records:
            print(f"  ℹ️  Permission Set לא קיים — יוצר...")
            r = requests.post(f"{api}/sobjects/PermissionSet",
                headers=headers,
                json={"Name": PERMISSION_SET_NAME, "Label": "MOTSF Full Access"},
                timeout=30)
            if r.status_code not in (200, 201):
                print(f"  ❌ יצירה נכשלה: {r.text}")
                ps_id = None
            else:
                ps_id = r.json()["id"]
                print(f"  ✅ נוצר ({ps_id})")
        else:
            ps_id = ps_records[0]["Id"]
            print(f"  ✅ קיים ({ps_id})")

        if ps_id:
            # הוספת הרשאות לאובייקטים
            MOTSF_OBJECTS = [
                "Importer__c", "Request__c", "RequestProduct__c", "RequestProductClassification__c",
                "RequestAgent__c", "RequestApproval__c", "Document__c", "RequestLog__c",
                "RequestProductLog__c", "DocumentStatusLog__c", "Permit__c", "PermitProduct__c",
                "PermitAgent__c", "PermitProductClassification__c", "PermitStatusLog__c",
                "PermitProductStatusLog__c", "User__c",
            ]
            existing_op = {r["SobjectType"] for r in soql(api, headers,
                f"SELECT SobjectType FROM ObjectPermissions WHERE ParentId = '{ps_id}'")}
            for obj in MOTSF_OBJECTS:
                if obj in existing_op:
                    continue
                requests.post(f"{api}/sobjects/ObjectPermissions", headers=headers, json={
                    "ParentId": ps_id, "SobjectType": obj,
                    "PermissionsRead": True, "PermissionsCreate": True,
                    "PermissionsEdit": True, "PermissionsDelete": True,
                    "PermissionsViewAllRecords": True, "PermissionsModifyAllRecords": True,
                }, timeout=30)
            print(f"  ✅ הרשאות אובייקטים הוגדרו")

            # שיוך למשתמש
            existing = soql(api, headers,
                f"SELECT Id FROM PermissionSetAssignment WHERE PermissionSetId = '{ps_id}' AND AssigneeId = '{user_id}'")
            if existing:
                print(f"  ✅ Permission Set כבר משויך למשתמש")
            else:
                r = requests.post(f"{api}/sobjects/PermissionSetAssignment",
                    headers=headers,
                    json={"PermissionSetId": ps_id, "AssigneeId": user_id},
                    timeout=30)
                if r.status_code in (200, 201):
                    print(f"  ✅ Permission Set שויך בהצלחה!")
                else:
                    print(f"  ❌ שיוך נכשל: {r.text}")

    # -----------------------------------------------------------------------
    # 4. בדיקת נגישות לאובייקטים
    # -----------------------------------------------------------------------
    print("\n" + "="*60)
    print("🔍  בדיקת נגישות לאובייקטים")
    print("="*60)
    MAIN_OBJECTS = ["Importer__c", "Request__c", "Permit__c", "Document__c"]
    for obj in MAIN_OBJECTS:
        r = requests.get(f"{api}/sobjects/{obj}", headers=headers, timeout=15)
        status = "✅" if r.status_code == 200 else f"❌ HTTP {r.status_code}"
        print(f"  {status}  {obj}")

    print("\n\n✅ סיום!")
    print("   רענן את הדפדפן ולחץ על App Launcher (9 נקודות) → חפש 'מנהלת תחום יבוא'")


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
