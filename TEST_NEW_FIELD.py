"""
TEST_NEW_FIELD.py
-----------------
בדיקת אבחון: האם שדה חדש לגמרי מופיע ב-describe?

אם כן  → הבעיה ספציפית ל-zombie fields. הפתרון: מחק zombies ופרוס מחדש.
אם לא → יש בעיה עמוקה יותר (הרשאות Connected App / Profile).

הקובץ יוצר TestField9999__c על Request__c דרך Tooling API,
ממתין 5 שניות, בודק ב-describe, ומוחק.
"""

import jwt, time, requests, sys
from pathlib import Path

FOLDER = Path(__file__).parent
if not (FOLDER / "Agentic.txt").exists():
    FOLDER = FOLDER.parent

KEY_FILE    = FOLDER / "server.key"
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

private_key = KEY_FILE.read_text()


def run(instance_url, access_token):
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }
    FIELD_FULL = "Request__c.TestField9999__c"

    # --- שלב 1: יצירת שדה חדש לגמרי ---
    print("\n" + "="*60)
    print("📝  שלב 1: יצירת TestField9999__c על Request__c")
    print("="*60)
    body = {
        "FullName": FIELD_FULL,
        "Metadata": {
            "type": "Checkbox",
            "label": "Test Field 9999",
            "defaultValue": False,
        }
    }
    r = requests.post(
        f"{instance_url}/services/data/v60.0/tooling/sobjects/CustomField",
        headers=headers, json=body, timeout=30
    )
    print(f"  status: {r.status_code}")
    resp_data = r.json() if r.headers.get("Content-Type", "").startswith("application/json") else {}
    if r.status_code in (200, 201):
        field_id = resp_data.get("id", "")
        print(f"  ✅ נוצר! id={field_id}")
    elif "DUPLICATE" in r.text or "already" in r.text.lower():
        print("  ⚠️  השדה כבר קיים — ממשיך לבדיקה")
        field_id = None
    else:
        print(f"  ❌ יצירה נכשלה: {r.text[:400]}")
        return

    # --- שלב 2: המתנה ---
    print("\n⏳  ממתין 5 שניות ל-Salesforce לעבד...")
    time.sleep(5)

    # --- שלב 3: בדיקה ב-describe ---
    print("\n" + "="*60)
    print("🔎  שלב 2: בדיקה ב-REST describe")
    print("="*60)
    r2 = requests.get(
        f"{instance_url}/services/data/v60.0/sobjects/Request__c/describe",
        headers=headers, timeout=30
    )
    if r2.status_code != 200:
        print(f"  ❌ describe נכשל: {r2.status_code} {r2.text[:200]}")
        return

    field_names = {f["name"] for f in r2.json().get("fields", [])}
    if "TestField9999__c" in field_names:
        print("  ✅✅✅ השדה החדש מופיע ב-describe!")
        print("  → הבעיה ספציפית ל-zombie fields.")
        print("  → הפתרון: הרץ FIX_ZOMBIE_FIELDS.py")
    else:
        print("  ❌  השדה החדש לא מופיע ב-describe.")
        print("  → יש בעיה עמוקה יותר — בדוק הרשאות Connected App / Profile.")
        print(f"  → סה\"כ שדות ב-describe כרגע: {len(field_names)}")

    # --- שלב 4: מחיקת שדה הבדיקה ---
    print("\n" + "="*60)
    print("🗑️   שלב 3: מחיקת שדה הבדיקה")
    print("="*60)
    if field_id:
        r3 = requests.delete(
            f"{instance_url}/services/data/v60.0/tooling/sobjects/CustomField/{field_id}",
            headers=headers, timeout=30
        )
        if r3.status_code == 204:
            print("  ✅ נמחק בהצלחה")
        else:
            print(f"  ⚠️  מחיקה נכשלה ({r3.status_code}): {r3.text[:200]}")
            print("  → מחק ידנית מ-Setup > Object Manager > Request__c > Fields")
    else:
        print("  ℹ️  לא נוצר field_id — מחק ידנית אם נוצר שדה TestField9999__c")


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
