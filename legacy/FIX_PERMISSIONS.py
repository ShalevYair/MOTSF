"""
FIX_PERMISSIONS.py
------------------
מוסיף הרשאות CRUD מלאות לכל האובייקטים המותאמים של MOTSF
לפרופיל System Administrator (ולכל פרופיל אחר שתגדיר).

מה הסקריפט עושה:
  1. שולף את רשימת הפרופילים הקיימים
  2. עבור כל אובייקט MOTSF — מוסיף ObjectPermissions ב-Profile דרך Metadata API
  3. מוסיף גם TabVisibility = DefaultOn לכל הטאבים
  4. בונה Permission Set "MOTSF_Full" ומוסיף אותו למשתמש הנוכחי
"""

import jwt, time, requests, sys, json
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

MOTSF_OBJECTS = [
    "Importer__c",
    "Request__c",
    "RequestProduct__c",
    "RequestProductClassification__c",
    "RequestAgent__c",
    "RequestApproval__c",
    "Document__c",
    "RequestLog__c",
    "RequestProductLog__c",
    "DocumentStatusLog__c",
    "Permit__c",
    "PermitProduct__c",
    "PermitAgent__c",
    "PermitProductClassification__c",
    "PermitStatusLog__c",
    "PermitProductStatusLog__c",
    "User__c",
]

PERMISSION_SET_NAME = "MOTSF_Full"
PERMISSION_SET_LABEL = "MOTSF Full Access"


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
    headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
    api = f"{instance_url}/services/data/v60.0"
    mdapi = sf.mdapi

    # -----------------------------------------------------------------------
    # 1. שליפת שמות הפרופילים הקיימים (כדי לדעת מה כבר יש)
    # -----------------------------------------------------------------------
    print("\n" + "="*60)
    print("👤  שליפת פרופילים קיימים")
    print("="*60)
    resp = requests.get(f"{api}/query?q=SELECT+Id,Name+FROM+Profile+ORDER+BY+Name",
                        headers=headers, timeout=30)
    profiles = resp.json().get("records", [])
    print("פרופילים זמינים:")
    for p in profiles:
        print(f"  • {p['Name']}  ({p['Id']})")

    # -----------------------------------------------------------------------
    # 2. יצירת Permission Set "MOTSF_Full" דרך Metadata API
    # -----------------------------------------------------------------------
    print("\n" + "="*60)
    print("🔑  יצירת Permission Set MOTSF_Full")
    print("="*60)

    obj_perms = []
    for obj in MOTSF_OBJECTS:
        obj_perms.append(mdapi.ObjectPermissions(
            object=obj,
            allowCreate=True,
            allowRead=True,
            allowEdit=True,
            allowDelete=True,
            modifyAllRecords=True,
            viewAllRecords=True,
        ))

    tab_settings = []
    for obj in MOTSF_OBJECTS:
        tab_name = obj  # e.g. "Request__c"
        tab_settings.append(mdapi.PermissionSetTabSetting(
            tab=tab_name,
            visibility=mdapi.PermissionSetTabVisibility("Visible"),
        ))

    pset = mdapi.PermissionSet(
        fullName=PERMISSION_SET_NAME,
        label=PERMISSION_SET_LABEL,
        objectPermissions=obj_perms,
        tabSettings=tab_settings,
    )

    try:
        mdapi.PermissionSet.create(pset)
        print(f"  ✅ Permission Set '{PERMISSION_SET_NAME}' נוצר")
    except Exception as e:
        err = str(e)
        if any(m in err.lower() for m in ("already exists", "duplicate", "duplicate_value")):
            print(f"  ℹ️  כבר קיים — מעדכן...")
            try:
                mdapi.PermissionSet.update(pset)
                print(f"  ✅ עודכן בהצלחה")
            except Exception as e2:
                print(f"  ⚠️  עדכון נכשל: {e2}")
        else:
            print(f"  ❌ נכשל: {err}")

    # -----------------------------------------------------------------------
    # 3. שיוך Permission Set למשתמש הנוכחי
    # -----------------------------------------------------------------------
    print("\n" + "="*60)
    print("👤  שיוך Permission Set למשתמש הנוכחי")
    print("="*60)

    # שליפת UserId של המשתמש הנוכחי
    me_resp = requests.get(f"{api}/query?q=SELECT+Id,Name+FROM+User+WHERE+Username='{cfg['username']}'",
                           headers=headers, timeout=30)
    me_records = me_resp.json().get("records", [])
    if not me_records:
        print(f"  ⚠️  לא נמצא משתמש עם username '{cfg['username']}'")
        user_id = None
    else:
        user_id = me_records[0]["Id"]
        print(f"  משתמש: {me_records[0]['Name']} ({user_id})")

    # שליפת PermissionSetId
    ps_resp = requests.get(
        f"{api}/query?q=SELECT+Id+FROM+PermissionSet+WHERE+Name='{PERMISSION_SET_NAME}'",
        headers=headers, timeout=30)
    ps_records = ps_resp.json().get("records", [])

    if not ps_records:
        print(f"  ⚠️  Permission Set '{PERMISSION_SET_NAME}' לא נמצא — דלג על שיוך")
    elif user_id:
        ps_id = ps_records[0]["Id"]
        # בדיקה אם כבר שויך
        existing = requests.get(
            f"{api}/query?q=SELECT+Id+FROM+PermissionSetAssignment+WHERE+PermissionSetId='{ps_id}'+AND+AssigneeId='{user_id}'",
            headers=headers, timeout=30).json().get("records", [])

        if existing:
            print(f"  ✅ Permission Set כבר שויך למשתמש")
        else:
            assign_resp = requests.post(
                f"{api}/sobjects/PermissionSetAssignment",
                headers=headers,
                json={"PermissionSetId": ps_id, "AssigneeId": user_id},
                timeout=30,
            )
            if assign_resp.status_code in (200, 201):
                print(f"  ✅ שויך בהצלחה!")
            else:
                print(f"  ❌ שיוך נכשל: {assign_resp.text}")

    # -----------------------------------------------------------------------
    # 4. עדכון Profile System Administrator — TabVisibility
    # -----------------------------------------------------------------------
    print("\n" + "="*60)
    print("📑  עדכון Profile System Administrator — נראות טאבים")
    print("="*60)

    admin_tabs = []
    for obj in MOTSF_OBJECTS:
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
        print("  ✅ Profile Admin עודכן — טאבים פעילים")
    except Exception as e:
        print(f"  ⚠️  עדכון Profile נכשל (לא קריטי): {e}")
        print("     ניתן לפתוח ידנית: Setup → Profiles → System Administrator → Object Settings")

    # -----------------------------------------------------------------------
    # 5. בדיקת הרשאות קיימות דרך REST
    # -----------------------------------------------------------------------
    print("\n" + "="*60)
    print("🔍  בדיקת נגישות לאובייקטים")
    print("="*60)
    ok, fail = [], []
    for obj in MOTSF_OBJECTS:
        r = requests.get(f"{api}/sobjects/{obj}", headers=headers, timeout=15)
        if r.status_code == 200:
            ok.append(obj)
        else:
            fail.append((obj, r.status_code))

    print(f"  ✅ נגישים: {len(ok)}")
    if fail:
        print(f"  ❌ לא נגישים:")
        for name, code in fail:
            print(f"     {name}: HTTP {code}")
    else:
        print("  🎉 כל האובייקטים נגישים!")

    print("\n\n✅ סיום! רענן את הדפדפן ב-Salesforce ובדוק את הטאבים.")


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
