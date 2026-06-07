"""
טסט פשוט — יצירת Page Layout אחד על Request__c
עם סעיף אחד ו-2 שדות.
אם עובד — נרחיב לכל הטפסים.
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
        sys.exit(f"❌ לא נמצא בקובץ: {req}")

private_key = KEY_FILE.read_text()


def run(instance_url, access_token):
    sf = Salesforce(instance_url=instance_url, session_id=access_token)
    mdapi = sf.mdapi

    print("\n🏗️  יוצר Page Layout טסט על Request__c ...")
    try:
        layout = mdapi.Layout(
            fullName="Request__c-Request Layout Test",
            layoutSections=[
                mdapi.LayoutSection(
                    label="נתוני בקשה",
                    style=mdapi.LayoutSectionStyle("TwoColumnsTopToBottom"),
                    layoutColumns=[
                        mdapi.LayoutColumn(layoutItems=[
                            mdapi.LayoutItem(
                                field="Name",
                                behavior=mdapi.UiBehavior("Required"),
                            ),
                            mdapi.LayoutItem(
                                field="RequestTypeCd__c",
                                behavior=mdapi.UiBehavior("Required"),
                            ),
                        ]),
                        mdapi.LayoutColumn(layoutItems=[
                            mdapi.LayoutItem(
                                field="Status__c",
                                behavior=mdapi.UiBehavior("Edit"),
                            ),
                        ]),
                    ],
                ),
            ],
        )
        mdapi.Layout.create(layout)
        print("✅ Layout נוצר בהצלחה!")
    except Exception as e:
        print(f"❌ נכשל: {e}")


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
        print("✅ התחברת!")
        run(data["instance_url"], data["access_token"])
        sys.exit(0)
    err = data.get("error", "")
    print(f"❌ [{resp.status_code}]: {err} - {data.get('error_description')}")
    if err != "invalid_grant" or "audience" not in str(data.get("error_description", "")).lower():
        break

sys.exit(1)
