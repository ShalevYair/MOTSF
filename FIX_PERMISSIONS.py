"""
FIX_PERMISSIONS.py
------------------
מוסיף הרשאות CRUD מלאות לכל האובייקטים המותאמים של MOTSF.

גישה: REST API בלבד (ללא Metadata API / zeep) —
  1. יוצר PermissionSet "MOTSF_Full" דרך /sobjects/PermissionSet
  2. מוסיף ObjectPermissions לכל אובייקט דרך /sobjects/ObjectPermissions
  3. משייך את ה-PermissionSet למשתמש הנוכחי
  4. מדפיס סיכום בדיקות נגישות
"""

import jwt, time, requests, sys
from pathlib import Path
from urllib.parse import quote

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


def soql(api, headers, query):
    r = requests.get(f"{api}/query?q={quote(query)}", headers=headers, timeout=30)
    r.raise_for_status()
    return r.json().get("records", [])


def post(api, headers, sobject, body):
    r = requests.post(f"{api}/sobjects/{sobject}", headers=headers, json=body, timeout=30)
    return r


def run(instance_url, access_token):
    headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
    api = f"{instance_url}/services/data/v60.0"

    # -----------------------------------------------------------------------
    # 1. שליפת UserId של המשתמש הנוכחי
    # -----------------------------------------------------------------------
    print("\n" + "="*60)
    print("👤  זיהוי משתמש נוכחי")
    print("="*60)
    users = soql(api, headers, f"SELECT Id, Name FROM User WHERE Username = '{cfg['username']}'")
    if not users:
        sys.exit(f"❌ לא נמצא משתמש עם username '{cfg['username']}'")
    user_id = users[0]["Id"]
    print(f"  ✅ {users[0]['Name']} ({user_id})")

    # -----------------------------------------------------------------------
    # 2. יצירת / שליפת Permission Set
    # -----------------------------------------------------------------------
    print("\n" + "="*60)
    print("🔑  Permission Set MOTSF_Full")
    print("="*60)
    existing_ps = soql(api, headers, f"SELECT Id FROM PermissionSet WHERE Name = '{PERMISSION_SET_NAME}'")
    if existing_ps:
        ps_id = existing_ps[0]["Id"]
        print(f"  ℹ️  כבר קיים ({ps_id})")
    else:
        r = post(api, headers, "PermissionSet", {
            "Name": PERMISSION_SET_NAME,
            "Label": PERMISSION_SET_LABEL,
        })
        if r.status_code not in (200, 201):
            sys.exit(f"❌ יצירת PermissionSet נכשלה: {r.text}")
        ps_id = r.json()["id"]
        print(f"  ✅ נוצר ({ps_id})")

    # -----------------------------------------------------------------------
    # 3. הוספת ObjectPermissions לכל אובייקט
    # -----------------------------------------------------------------------
    print("\n" + "="*60)
    print("🛡️  הוספת ObjectPermissions")
    print("="*60)

    # שליפת ObjectPermissions קיימים כדי לא לכפול
    existing_op = soql(api, headers,
        f"SELECT SobjectType FROM ObjectPermissions WHERE ParentId = '{ps_id}'")
    already_granted = {r["SobjectType"] for r in existing_op}

    ok, fail = [], []
    for obj in MOTSF_OBJECTS:
        if obj in already_granted:
            print(f"  ℹ️  {obj} — כבר קיים")
            ok.append(obj)
            continue
        r = post(api, headers, "ObjectPermissions", {
            "ParentId": ps_id,
            "SobjectType": obj,
            "PermissionsRead": True,
            "PermissionsCreate": True,
            "PermissionsEdit": True,
            "PermissionsDelete": True,
            "PermissionsViewAllRecords": True,
            "PermissionsModifyAllRecords": True,
        })
        if r.status_code in (200, 201):
            print(f"  ✅ {obj}")
            ok.append(obj)
        else:
            err = r.json()
            # אובייקט לא קיים ב-Salesforce — דלג
            if any(e.get("errorCode") == "INVALID_TYPE" for e in err if isinstance(err, list)):
                print(f"  ⚠️  {obj} — לא קיים ב-Salesforce (דלג)")
            else:
                print(f"  ❌ {obj}: {err}")
                fail.append(obj)

    print(f"\n  סה\"כ: ✅ {len(ok)}  ❌ {len(fail)}")

    # -----------------------------------------------------------------------
    # 4. שיוך Permission Set למשתמש
    # -----------------------------------------------------------------------
    print("\n" + "="*60)
    print("👤  שיוך Permission Set למשתמש")
    print("="*60)
    existing_assign = soql(api, headers,
        f"SELECT Id FROM PermissionSetAssignment WHERE PermissionSetId = '{ps_id}' AND AssigneeId = '{user_id}'")
    if existing_assign:
        print(f"  ✅ כבר שויך")
    else:
        r = post(api, headers, "PermissionSetAssignment", {
            "PermissionSetId": ps_id,
            "AssigneeId": user_id,
        })
        if r.status_code in (200, 201):
            print(f"  ✅ שויך בהצלחה!")
        else:
            print(f"  ❌ שיוך נכשל: {r.text}")

    # -----------------------------------------------------------------------
    # 5. בדיקת נגישות סופית
    # -----------------------------------------------------------------------
    print("\n" + "="*60)
    print("🔍  בדיקת נגישות לאובייקטים")
    print("="*60)
    accessible, inaccessible = [], []
    for obj in MOTSF_OBJECTS:
        r = requests.get(f"{api}/sobjects/{obj}", headers=headers, timeout=15)
        if r.status_code == 200:
            accessible.append(obj)
        else:
            inaccessible.append((obj, r.status_code))

    print(f"  ✅ נגישים: {len(accessible)}")
    if inaccessible:
        print(f"  ❌ לא נגישים:")
        for name, code in inaccessible:
            print(f"     {name}: HTTP {code}")
    else:
        print("  🎉 כל האובייקטים נגישים!")

    print("\n✅ סיום! רענן את הדפדפן ב-Salesforce ובדוק את הטאבים.")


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
