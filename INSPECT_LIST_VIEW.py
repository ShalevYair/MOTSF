"""
שולף את הפורמט הפנימי של עמודות ListView מ-Salesforce.

הרץ כדי לגלות איך Salesforce מייצג שמות עמודות של custom fields.
הפלט יראה בדיוק את המחרוזות שצריך לשים ב-CREATE_LIST_VIEWS.py.

=== שימוש ===
1. הרץ את הקובץ
2. העתק את רשימת העמודות מהפלט
3. עדכן את CREATE_LIST_VIEWS.py בהתאם
"""

import jwt, time, requests, sys, json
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


def inspect_list_views(sf, instance_url, access_token):
    headers = {"Authorization": f"Bearer {access_token}"}
    api = f"{instance_url}/services/data/v60.0"

    # --- שלב 1: שליפת כל ה-ListViews של Request__c ו-Permit__c ---
    for obj_name in ("Request__c", "Permit__c"):
        print(f"\n{'='*60}")
        print(f"📋  ListViews של {obj_name}")
        print("=" * 60)

        soql = f"SELECT Id, Name, DeveloperName, IsSoqlCompatible FROM ListView WHERE SobjectType = '{obj_name}'"
        r = requests.get(f"{api}/query", params={"q": soql}, headers=headers, timeout=30)
        views = r.json().get("records", [])

        if not views:
            print(f"  ⚠️  לא נמצאו ListViews ל-{obj_name}")
            print(f"     צור List View אחד ידנית ב-Salesforce UI ואז הרץ שוב")
            continue

        for v in views:
            print(f"\n  ▶  {v['DeveloperName']} (Id: {v['Id']})")

        # --- שלב 2: קריאת מטדאטה של ה-ListView הראשון ---
        first = views[0]
        print(f"\n  🔍  קורא מטדאטה של: {first['DeveloperName']}")

        try:
            full_name = f"{obj_name}.{first['DeveloperName']}"
            result = sf.mdapi.ListView.read(full_name)
            print(f"\n  📄  fullName:     {getattr(result, 'fullName', 'N/A')}")
            print(f"  📄  label:        {getattr(result, 'label', 'N/A')}")
            print(f"  📄  filterScope:  {getattr(result, 'filterScope', 'N/A')}")

            columns = getattr(result, "columns", None)
            if columns:
                if isinstance(columns, str):
                    columns = [columns]
                print(f"\n  📊  עמודות ({len(columns)}):")
                for col in columns:
                    print(f"       \"{col}\"")
                print(f"\n  ✅  העתק את הרשימה הזו ל-CREATE_LIST_VIEWS.py")
            else:
                print("  ⚠️  לא נמצאו עמודות — ייתכן שהתצוגה ריקה")

            filters = getattr(result, "filters", None)
            if filters:
                print(f"\n  🔧  פילטרים:")
                if not isinstance(filters, list):
                    filters = [filters]
                for f in filters:
                    print(f"       field={getattr(f, 'field', '?')}  op={getattr(f, 'operation', '?')}  val={getattr(f, 'value', '?')}")

        except Exception as e:
            print(f"  ❌  readMetadata נכשל: {e}")
            print(f"\n  📡  מנסה Tooling API ...")
            r2 = requests.get(
                f"{api}/tooling/sobjects/ListView/{first['Id']}",
                headers=headers,
                timeout=30,
            )
            if r2.status_code == 200:
                data = r2.json()
                print(f"  Tooling API response:")
                print(json.dumps(data, ensure_ascii=False, indent=2)[:2000])
            else:
                print(f"  ❌  Tooling API נכשל: {r2.status_code} {r2.text[:300]}")


def run(instance_url, access_token):
    sf = Salesforce(instance_url=instance_url, session_id=access_token)
    inspect_list_views(sf, instance_url, access_token)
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
        run(data["instance_url"], data["access_token"])
        sys.exit(0)

    err = data.get("error", "")
    print(f"❌ נכשל [{resp.status_code}]: {err} - {data.get('error_description')}")
    if err != "invalid_grant" or "audience" not in str(data.get("error_description", "")).lower():
        break

sys.exit(1)
