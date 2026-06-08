"""
INSPECT_FIELDS.py
-----------------
שולף שמות שדות מ-Salesforce עבור הישויות הרלוונטיות ל-Flows.
הרץ וציין את הפלט כדי לוודא שמות שדות לפני יצירת Flows.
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

# הישויות שנרצה לבדוק
OBJECTS_TO_CHECK = [
    "RequestProduct__c",
    "Request__c",
    "RequestProductClassification__c",
    "RequestDocument__c",
    "License__c",
    "LicenseProduct__c",
    "LicenseAgent__c",
    "LicenseProductClassification__c",
    "RequestApproval__c",
    "RequestLog__c",
    "RequestProductLog__c",
    "RequestDocumentLog__c",
    "LicenseStatusLog__c",
    "LicenseProductStatusLog__c",
]


def try_login(aud):
    payload = {"iss": cfg["consumer_key"], "sub": cfg["username"],
               "aud": aud, "exp": int(time.time()) + 300}
    assertion = jwt.encode(payload, private_key, algorithm="RS256")
    return requests.post(
        f"{cfg['base_url']}/services/oauth2/token",
        data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion},
        timeout=30,
    )


def get_fields(instance_url, access_token, obj_name):
    headers = {"Authorization": f"Bearer {access_token}"}
    r = requests.get(
        f"{instance_url}/services/data/v60.0/sobjects/{obj_name}/describe",
        headers=headers, timeout=30,
    )
    if r.status_code != 200:
        return None, r.status_code
    return r.json().get("fields", []), 200


def run(instance_url, access_token):
    for obj in OBJECTS_TO_CHECK:
        print(f"\n{'='*60}")
        print(f"📋 {obj}")
        print(f"{'='*60}")
        fields, status = get_fields(instance_url, access_token, obj)
        if fields is None:
            print(f"  ❌ לא נמצא (status {status})")
            continue
        custom_fields = [f for f in fields if f["name"].endswith("__c")]
        lookup_fields = [f for f in fields if f["type"] in ("reference",)]
        print(f"  סה\"כ שדות: {len(fields)} ({len(custom_fields)} custom)")
        print(f"\n  Custom Fields:")
        for f in sorted(custom_fields, key=lambda x: x["name"]):
            print(f"    {f['name']:45} | {f['type']:15} | {f['label']}")
        if lookup_fields:
            print(f"\n  Lookup/Reference Fields (כולל standard):")
            for f in sorted(lookup_fields, key=lambda x: x["name"]):
                refs = ", ".join(f.get("referenceTo", []))
                print(f"    {f['name']:45} | → {refs:25} | {f['label']}")


for aud in ("https://test.salesforce.com", cfg["base_url"]):
    print(f"\n🔑 מנסה אימות (aud={aud}) ...")
    resp = try_login(aud)
    data = resp.json()
    if resp.status_code == 200:
        print("✅ התחברות הצליחה!")
        run(data["instance_url"], data["access_token"])
        sys.exit(0)
    err = data.get("error", "")
    if err != "invalid_grant" or "audience" not in str(data.get("error_description", "")).lower():
        break

sys.exit(1)
