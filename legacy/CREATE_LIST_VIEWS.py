"""
יצירת List Views ב-Salesforce דרך Metadata API.

=== מה גילינו עד כה ===

ניסיון 1 — עם prefix אובייקט: "REQUEST__C.NAME"
  ❌ נכשל — Could not resolve list view column: REQUEST__C.NAME

ניסיון 2 — ללא prefix: "NAME", "STATUS__C"
  ✅ NAME עובד
  ❌ STATUS__C נכשל — Could not resolve list view column: STATUS__C

מסקנה:
- שדות רגילים (Name, CreatedDate וכו') — עובד ללא prefix: "NAME", "CREATED_DATE"
- Custom fields — השם "STATUS__C" לא מזוהה. Salesforce משתמש בשם עמודה פנימי
  שאינו זהה לאחד מהשניים שניסינו.

=== מה לעשות בהמשך ===

לשלוף ListView קיים מ-Salesforce כדי לראות את השם הפנימי של עמודות custom fields.
אפשר דרך Tooling API:
  GET /services/data/vXX.0/tooling/sobjects/ListView/{id}
או דרך SOQL על ListView object:
  SELECT Id, Name, SobjectType, IsSoqlCompatible FROM ListView WHERE SobjectType = 'Request__c'
ואז לקרוא את ה-ListViewChartData או לעשות readMetadata על ListView קיים.

הדרך הכי ישירה: ליצור List View אחד ידנית ב-Salesforce UI, ואז לעשות:
  mdapi.ListView.read("Request__c.AllRequests")
ולראות בדיוק איך Salesforce מייצג את העמודות.
"""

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

for req in ("base_url", "username", "consumer_key"):
    if not cfg.get(req):
        sys.exit(f"❌ לא נמצא בקובץ: {req}")

private_key = KEY_FILE.read_text()
print(f"➡️  Username: {cfg['username']}")
print(f"➡️  Base URL: {cfg['base_url']}")

# ---------------------------------------------------------------------------
# הגדרת List Views
# פורמט עמודות: ללא prefix אובייקט
#   - שדות רגילים: NAME, CREATED_DATE, LAST_MODIFIED_DATE
#   - Custom fields: STATUS__C, COMPANY_NAME__C (ללא REQUEST__C. לפני)
# ---------------------------------------------------------------------------

REQUEST_COLUMNS = [
    "NAME",
    "STATUS__C",
    "REQUEST_TYPE_CD__C",
    "COMPANY_NAME__C",
    "APPLICANT_FIRST_NAME__C",
    "APPLICANT_LAST_NAME__C",
    "APPLICANT_EMAIL__C",
    "APPLICANT_PHONE_NUMBER__C",
    "IMPORTER_TYPE_CD__C",
    "CREATED_DATE",
    "LAST_MODIFIED_DATE",
]

PERMIT_COLUMNS = [
    "NAME",
    "STATUS__C",
    "COMPANY_NAME__C",
    "APPLICANT_FIRST_NAME__C",
    "APPLICANT_LAST_NAME__C",
    "APPLICANT_EMAIL__C",
    "IMPORTER_TYPE_CD__C",
    "IMPORTER_ENTITY_CD__C",
    "CREATE_DATE__C",
    "CREATED_DATE",
]

LIST_VIEWS = [
    {
        "fullName": "Request__c.ImportManagerAllRequests",
        "label": "כל הבקשות",
        "filterScope": "Everything",
        "columns": REQUEST_COLUMNS,
    },
    {
        "fullName": "Request__c.ImportManagerPendingRequests",
        "label": "בקשות ממתינות לטיפול",
        "filterScope": "Everything",
        "columns": REQUEST_COLUMNS,
        "filters": [
            {
                "field": "STATUS__C",
                "operation": "equals",
                "value": "ממתינה לאישור מנהל,ממתינה להפקת רישיון",
            },
        ],
    },
    {
        "fullName": "Permit__c.ImportManagerAllPermits",
        "label": "כל הרישיונות",
        "filterScope": "Everything",
        "columns": PERMIT_COLUMNS,
    },
    {
        "fullName": "Permit__c.ImportManagerActivePermits",
        "label": "רישיונות פעילים",
        "filterScope": "Everything",
        "columns": PERMIT_COLUMNS,
        "filters": [
            {
                "field": "STATUS__C",
                "operation": "equals",
                "value": "פעיל",
            },
        ],
    },
]


def create_list_views(mdapi):
    print("\n" + "=" * 60)
    print("📋  יצירת List Views")
    print("=" * 60)
    success, skipped, failures = 0, 0, []

    for lv in LIST_VIEWS:
        print(f"\n  ▶  {lv['fullName']} ...")
        try:
            filters = []
            for f in lv.get("filters", []):
                filters.append(
                    mdapi.ListViewFilter(
                        field=f["field"],
                        operation=mdapi.FilterOperation(f["operation"]),
                        value=f["value"],
                    )
                )

            view = mdapi.ListView(
                fullName=lv["fullName"],
                label=lv["label"],
                filterScope=mdapi.FilterScope(lv["filterScope"]),
                columns=lv["columns"],
                filters=filters if filters else None,
            )
            mdapi.ListView.create(view)
            print(f"     ✅ נוצר")
            success += 1

        except Exception as e:
            err = str(e)
            if any(m.lower() in err.lower() for m in ("already exists", "duplicate", "DUPLICATE_DEVELOPER_NAME")):
                print(f"     ✅ כבר קיים — דולג")
                skipped += 1
            else:
                print(f"     ❌ נכשל: {err}")
                failures.append((lv["fullName"], err))

    print(f"\n{'='*60}")
    print(f"  סיכום: ✅ נוצרו {success}  |  ⏭  קיימים {skipped}  |  ❌ נכשלו {len(failures)}")
    if failures:
        print("\n  כשלונות:")
        for name, err in failures:
            print(f"    ❌ {name}")
            print(f"       {err[:300]}")


def run(instance_url, access_token):
    sf = Salesforce(instance_url=instance_url, session_id=access_token)
    create_list_views(sf.mdapi)
    print("\n✅ סיום!")


# ---------------------------------------------------------------------------
# אימות JWT
# ---------------------------------------------------------------------------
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
        data={
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "assertion": assertion,
        },
        timeout=30,
    )
    data = resp.json()

    if resp.status_code == 200:
        print("✅ התחברת בהצלחה!")
        print(f"   instance_url: {data.get('instance_url')}")
        run(data["instance_url"], data["access_token"])
        sys.exit(0)

    err = data.get("error", "")
    print(f"❌ נכשל [{resp.status_code}]: {err} - {data.get('error_description')}")
    if err != "invalid_grant" or "audience" not in str(data.get("error_description", "")).lower():
        break

sys.exit(1)
