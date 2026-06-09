"""
DEBUG_FIELD.py
--------------
מאתר את השדות הקיימים על Request__c בכל הסטטוסים, כולל InDevelopment.
"""

import jwt, time, requests, sys
from pathlib import Path

FOLDER = Path(__file__).parent
if not (FOLDER / "Agentic.txt").exists():
    FOLDER = FOLDER.parent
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
    headers = {"Authorization": f"Bearer {access_token}"}
    tooling = f"{instance_url}/services/data/v60.0/tooling"

    # --- נסיון יצירת Checkbox אחד ---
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
    r = requests.post(f"{tooling}/sobjects/CustomField",
                      headers={**headers, "Content-Type": "application/json"},
                      json=body, timeout=30)
    print(f"  Status: {r.status_code}")
    print(f"  Body:   {r.text}")

    # --- נסיון יצירת Lookup אחד ---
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
    r2 = requests.post(f"{tooling}/sobjects/CustomField",
                       headers={**headers, "Content-Type": "application/json"},
                       json=body2, timeout=30)
    print(f"  Status: {r2.status_code}")
    print(f"  Body:   {r2.text}")

    # --- שאילתא 1: לפי EntityDefinition ---
    print("\n" + "="*60)
    print("🔎 שאילתא 1: CustomField לפי EntityDefinition")
    print("="*60)
    q1 = "SELECT Id, DeveloperName, ManageableState FROM CustomField WHERE EntityDefinition.QualifiedApiName = 'Request__c'"
    r = requests.get(f"{tooling}/query", headers=headers, params={"q": q1}, timeout=30)
    print(f"  Status: {r.status_code}")
    data = r.json()
    print(f"  סה\"כ: {data.get('totalSize', '?')}")
    for rec in data.get("records", []):
        print(f"    {rec.get('DeveloperName'):50} | ManageableState={rec.get('ManageableState')}")

    # --- שאילתא 2: מציאת EntityDefinition Id ---
    print("\n" + "="*60)
    print("🔎 שאילתא 2: EntityDefinition Id של Request__c")
    print("="*60)
    q3 = "SELECT Id, QualifiedApiName FROM EntityDefinition WHERE QualifiedApiName = 'Request__c'"
    r3 = requests.get(f"{tooling}/query", headers=headers, params={"q": q3}, timeout=30)
    print(f"  Status: {r3.status_code}")
    data3 = r3.json()
    for rec in data3.get("records", []):
        entity_id = rec.get("Id")
        print(f"  EntityDefinition.Id = {entity_id}")

        print("\n" + "="*60)
        print(f"🔎 שאילתא 3: CustomField לפי TableEnumOrId={entity_id}")
        print("="*60)
        q4 = f"SELECT Id, DeveloperName, ManageableState FROM CustomField WHERE TableEnumOrId = '{entity_id}'"
        r4 = requests.get(f"{tooling}/query", headers=headers, params={"q": q4}, timeout=30)
        print(f"  Status: {r4.status_code}")
        data4 = r4.json()
        print(f"  סה\"כ: {data4.get('totalSize', '?')}")
        for rec4 in data4.get("records", []):
            print(f"    {rec4.get('DeveloperName'):50} | {rec4.get('ManageableState')}")


for aud in ("https://test.salesforce.com", cfg["base_url"]):
    print(f"\n🔑 מנסה אימות (aud={aud}) ...")
    payload = {
        "iss": cfg["consumer_key"], "sub": cfg["username"],
        "aud": aud, "exp": int(time.time()) + 300,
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
