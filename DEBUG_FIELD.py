"""
DEBUG_FIELD.py
--------------
מציג את התגובה הגולמית מ-Tooling API כדי להבין למה השדות לא נוצרים.
מריץ פעם אחת ומדווח מה קורה.
"""

import jwt, time, requests, sys
from pathlib import Path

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

private_key = KEY_FILE.read_text()


def run(instance_url, access_token):
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }
    tooling_url = f"{instance_url}/services/data/v60.0/tooling"

    # --- 1. נסיון ליצור שדה Checkbox אחד ---
    print("\n" + "="*60)
    print("🔧 נסיון יצירת Request__c.AllProductsApproved__c")
    print("="*60)
    body = {
        "FullName": "Request__c.AllProductsApproved__c",
        "Metadata": {
            "label": "כל התוצרים מאושרים",
            "type": "Checkbox",
            "defaultValue": False,
        }
    }
    r = requests.post(f"{tooling_url}/sobjects/CustomField",
                      headers=headers, json=body, timeout=30)
    print(f"  Status: {r.status_code}")
    print(f"  Body:   {r.text}")

    # --- 2. נסיון ליצור שדה Lookup אחד ---
    print("\n" + "="*60)
    print("🔧 נסיון יצירת Request__c.LicenseId__c")
    print("="*60)
    body2 = {
        "FullName": "Request__c.LicenseId__c",
        "Metadata": {
            "label": "מספר רישיון",
            "type": "Lookup",
            "referenceTo": "License__c",
            "relationshipName": "Request_LicenseId",
            "deleteConstraint": "SetNull",
        }
    }
    r2 = requests.post(f"{tooling_url}/sobjects/CustomField",
                       headers=headers, json=body2, timeout=30)
    print(f"  Status: {r2.status_code}")
    print(f"  Body:   {r2.text}")

    # --- 3. שאילתא מה CustomFieldים קיימים על Request__c ---
    print("\n" + "="*60)
    print("🔎 שאילתא: אילו CustomFields קיימים על Request__c?")
    print("="*60)
    q = "SELECT Id, DeveloperName, NamespacePrefix FROM CustomField WHERE TableEnumOrId='Request__c'"
    r3 = requests.get(f"{tooling_url}/query",
                      headers=headers,
                      params={"q": q},
                      timeout=30)
    print(f"  Status: {r3.status_code}")
    data = r3.json()
    records = data.get("records", [])
    print(f"  סה״כ שדות: {data.get('totalSize', '?')}")
    for rec in records:
        print(f"    {rec.get('DeveloperName')}")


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
